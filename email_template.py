"""Template-based formal English quotation email and Kannada summary builder.

Generates clean business quotation emails and Kannada spoken summaries
without any LLM or external API calls. Now supports owner_name and
customer_email to appear in the generated email.
"""

from __future__ import annotations

from typing import Any


def format_inr(value: int | float | None) -> str:
    """Format a numeric amount in the Indian numbering system (e.g. 1,70,000)."""
    if value is None:
        return "[Pending]"

    if isinstance(value, float) and not value.is_integer():
        integer_part, decimal_part = f"{value:.2f}".split(".")
    else:
        integer_part, decimal_part = str(int(value)), ""

    negative = integer_part.startswith("-")
    digits = integer_part.lstrip("-")

    if len(digits) > 3:
        last_three = digits[-3:]
        rest = digits[:-3]
        groups = []
        while len(rest) > 2:
            groups.append(rest[-2:])
            rest = rest[:-2]
        if rest:
            groups.append(rest)
        formatted = ",".join(reversed(groups)) + "," + last_three
    else:
        formatted = digits

    if negative:
        formatted = "-" + formatted
    if decimal_part:
        formatted = f"{formatted}.{decimal_part}"
    return formatted


def _display(value: Any, fallback: str = "[Pending]") -> str:
    """Format a field value cleanly for display inside templates."""
    if value is None or str(value).strip() == "":
        return fallback
    return str(value).strip()


def generate_quotation_email(
    fields: dict[str, Any],
    shop_name: str = "Sri Lakshmi Enterprises",
    owner_name: str = "",
    customer_email: str = "",
) -> dict[str, str]:
    """Generate a formal English quotation email subject and body from parsed fields."""
    customer = _display(fields.get("customer"), "Customer")
    product = _display(fields.get("product"), "[Product]")
    quantity = _display(fields.get("quantity"), "[Quantity]")
    rate_str = f"Rs. {format_inr(fields.get('rate'))}" if fields.get("rate") is not None else "[Rate]"
    total_str = (
        f"Rs. {format_inr(fields.get('total'))}" if fields.get("total") is not None else "[Total]"
    )
    delivery = _display(fields.get("delivery"), "[Delivery Timeline]")

    # Build signature — show owner name if provided, otherwise just shop name
    if owner_name and owner_name.strip():
        signature = f"{owner_name.strip()}\n{shop_name}"
    else:
        signature = shop_name

    # Build recipient line for subject
    recipient_display = customer_email if customer_email else customer

    subject = f"Quotation for {quantity} x {product} — {customer}"

    body = (
        f"Dear {customer},\n\n"
        "Thank you for your inquiry. Please find below our quotation for your requirement:\n\n"
        f"  Product         : {product}\n"
        f"  Quantity        : {quantity}\n"
        f"  Unit Rate       : {rate_str}\n"
        f"  Total Amount    : {total_str}\n"
        f"  Delivery        : {delivery}\n"
    )

    if customer_email:
        body += f"  Sending To      : {customer_email}\n"

    body += (
        "\nThis quotation is valid for 7 days from the date of issue.\n"
        "Please let us know if you would like to proceed or need any changes.\n\n"
        "Warm regards,\n"
        f"{signature}"
    )

    return {
        "subject": subject,
        "body": body,
    }


def build_kannada_summary(
    fields: dict[str, Any],
    missing_field: str | None = None,
    follow_up_question: dict[str, str] | None = None,
) -> dict[str, str]:
    """Build Kannada spoken summary (Kannada script + Kanglish) ending with Kalisali?"""
    if missing_field and follow_up_question:
        return {
            "kn_script": follow_up_question["kn_script"],
            "kn_latin": follow_up_question["kn_latin"],
            "en": follow_up_question["en"],
        }

    customer = _display(fields.get("customer"))
    product = _display(fields.get("product"))
    quantity = _display(fields.get("quantity"))
    rate_str = format_inr(fields.get("rate"))
    total_str = format_inr(fields.get("total"))
    delivery = _display(fields.get("delivery"))

    kn_script = (
        f"{customer} ಅವರಿಗೆ {quantity} {product} ಕೊಟೇಶನ್. "
        f"ದರ {rate_str} ರೂಪಾಯಿ, ಒಟ್ಟು {total_str} ರೂಪಾಯಿ. "
        f"ಡೆಲಿವರಿ {delivery}. ಕಳಿಸಲಿ?"
    )
    kn_latin = (
        f"{customer} avarige {quantity} {product} quotation. "
        f"Rate {rate_str} rupees, total {total_str} rupees. "
        f"Delivery {delivery}. Kalisali?"
    )
    en = (
        f"Quotation for {customer}: {quantity} {product} at Rs. {rate_str} each, "
        f"total Rs. {total_str}, delivery {delivery}. Should I send?"
    )

    return {
        "kn_script": kn_script,
        "kn_latin": kn_latin,
        "en": en,
    }
