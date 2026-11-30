"""FastAPI backend for Shop Voice — with owner name, email recipient, and editable email body."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from backend.email_template import (
    build_kannada_summary,
    format_inr,
    generate_quotation_email,
)
from backend.parser import (
    apply_correction,
    build_parse_result,
    is_send_command,
    parse_quotation_text,
)

BASE_DIR = Path(__file__).resolve().parent.parent
FRONTEND_DIR = BASE_DIR / "frontend"

app = FastAPI(
    title="Shop Voice API",
    description="Voice-first Kanglish quotation generator for small shop owners.",
    version="2.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


class QuotationFields(BaseModel):
    customer: str | None = None
    product: str | None = None
    quantity: int | None = None
    rate: float | int | None = None
    delivery: str | None = None
    total: float | int | None = None


class ParseRequest(BaseModel):
    text: str = Field(..., min_length=1)
    shop_name: str = Field(default="Sri Lakshmi Enterprises")
    owner_name: str = Field(default="")
    customer_email: str = Field(default="")


class CorrectRequest(BaseModel):
    fields: QuotationFields
    correction_text: str = Field(..., min_length=1)
    target_field: str | None = Field(default=None)
    shop_name: str = Field(default="Sri Lakshmi Enterprises")
    owner_name: str = Field(default="")
    customer_email: str = Field(default="")


class RenderRequest(BaseModel):
    fields: QuotationFields
    shop_name: str = Field(default="Sri Lakshmi Enterprises")
    owner_name: str = Field(default="")
    customer_email: str = Field(default="")
    email_body_override: str | None = Field(default=None, description="User-edited email body text.")


class SendRequest(BaseModel):
    fields: QuotationFields
    customer_email: str = Field(default="")
    shop_name: str = Field(default="Sri Lakshmi Enterprises")
    owner_name: str = Field(default="")
    email_subject: str = Field(default="")
    email_body: str = Field(default="", description="Final (possibly hand-edited) email body.")


def _build_response_payload(
    parse_result,
    shop_name: str,
    owner_name: str = "",
    customer_email: str = "",
    email_body_override: str | None = None,
) -> dict[str, Any]:
    result_dict = parse_result.to_dict()
    email = generate_quotation_email(
        result_dict["fields"],
        shop_name=shop_name,
        owner_name=owner_name,
        customer_email=customer_email,
    )
    if email_body_override:
        email["body"] = email_body_override

    kannada_summary = build_kannada_summary(
        result_dict["fields"],
        missing_field=result_dict["missing_field"],
        follow_up_question=result_dict["follow_up_question"],
    )
    return {
        **result_dict,
        "email": email,
        "kannada_summary": kannada_summary,
        "formatted_rate": format_inr(result_dict["fields"].get("rate")),
        "formatted_total": format_inr(result_dict["fields"].get("total")),
    }


@app.get("/health")
def health_check() -> dict[str, str]:
    return {"status": "ok", "service": "shop-voice", "version": "2.0.0"}


@app.post("/parse")
def parse_quote(request: ParseRequest) -> dict[str, Any]:
    """Parse initial spoken or typed Kanglish/Kannada sentence."""
    parsed = parse_quotation_text(request.text)
    return _build_response_payload(
        parsed,
        shop_name=request.shop_name,
        owner_name=request.owner_name,
        customer_email=request.customer_email,
    )


@app.post("/correct")
def correct_quote(request: CorrectRequest) -> dict[str, Any]:
    """Apply a single-field correction or confirm send on 'kalisi'."""
    if is_send_command(request.correction_text):
        parsed = build_parse_result(request.fields.model_dump())
        payload = _build_response_payload(
            parsed,
            shop_name=request.shop_name,
            owner_name=request.owner_name,
            customer_email=request.customer_email,
        )
        payload["intent"] = "send"
        return payload

    corrected = apply_correction(
        current_fields=request.fields.model_dump(),
        correction_text=request.correction_text,
        target_field=request.target_field,
    )
    payload = _build_response_payload(
        corrected,
        shop_name=request.shop_name,
        owner_name=request.owner_name,
        customer_email=request.customer_email,
    )
    payload["intent"] = "correct"
    return payload


@app.post("/render")
def render_quote(request: RenderRequest) -> dict[str, Any]:
    """Recompute total and regenerate email after manual inline edits."""
    parsed = build_parse_result(request.fields.model_dump())
    return _build_response_payload(
        parsed,
        shop_name=request.shop_name,
        owner_name=request.owner_name,
        customer_email=request.customer_email,
        email_body_override=request.email_body_override,
    )


@app.post("/send")
def send_quote(request: SendRequest) -> dict[str, Any]:
    """Return a mock-send proof once all fields are filled. Accepts hand-edited email body."""
    parsed = build_parse_result(request.fields.model_dump())
    if not parsed.is_complete:
        raise HTTPException(
            status_code=400,
            detail={
                "message": "Cannot send quotation while fields are missing.",
                "missing_field": parsed.missing_field,
                "follow_up_question": parsed.follow_up_question,
            },
        )

    # Use provided (hand-edited) body/subject or regenerate
    if request.email_body:
        final_body = request.email_body
        final_subject = request.email_subject or f"Quotation — {parsed.fields.get('customer', '')}"
    else:
        email = generate_quotation_email(
            parsed.fields,
            shop_name=request.shop_name,
            owner_name=request.owner_name,
            customer_email=request.customer_email,
        )
        final_body = email["body"]
        final_subject = email["subject"]

    now = datetime.now(timezone.utc)
    proof_id = f"SV-{now.strftime('%Y%m%d')}-{uuid.uuid4().hex[:6].upper()}"
    recipient_label = request.customer_email or f"{parsed.fields['customer']} (no email provided)"

    return {
        "status": "SENT (MOCK)",
        "proof": {
            "reference_id": proof_id,
            "sent_at_utc": now.isoformat(),
            "recipient": recipient_label,
            "subject": final_subject,
            "total_amount": f"Rs. {format_inr(parsed.fields['total'])}",
            "delivery": parsed.fields["delivery"],
            "channel": "Email Quotation (Simulated)",
            "shop": request.shop_name,
            "sent_by": request.owner_name or "—",
        },
        "email": {"subject": final_subject, "body": final_body},
    }


if FRONTEND_DIR.exists():
    app.mount("/static", StaticFiles(directory=str(FRONTEND_DIR)), name="static")

    @app.get("/")
    def serve_frontend() -> FileResponse:
        return FileResponse(str(FRONTEND_DIR / "index.html"))
