"""Rule-based Kanglish and Kannada script quotation parser for Shop Voice.

Extracts structured quotation fields (customer, product, quantity, rate,
delivery) from spoken or typed Kannada-English ("Kanglish") and Kannada
Unicode sentences without requiring external APIs or ML models.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any

FIELD_ORDER = ("customer", "product", "quantity", "rate", "delivery")

MISSING_QUESTIONS: dict[str, dict[str, str]] = {
    "customer": {
        "en": "Who is the customer?",
        "kn_latin": "Customer hesaru enu?",
        "kn_script": "ಕಸ್ಟಮರ್ ಹೆಸರು ಏನು?",
    },
    "product": {
        "en": "Which product is the quotation for?",
        "kn_latin": "Yaava product quotation beku?",
        "kn_script": "ಯಾವ ಪ್ರಾಡಕ್ಟ್ ಕೊಟೇಶನ್ ಬೇಕು?",
    },
    "quantity": {
        "en": "What is the quantity?",
        "kn_latin": "Quantity eshtu beku?",
        "kn_script": "ಎಷ್ಟು ಪೀಸ್ ಬೇಕು?",
    },
    "rate": {
        "en": "What is the unit rate?",
        "kn_latin": "Rate eshtu?",
        "kn_script": "ದರ ಎಷ್ಟು?",
    },
    "delivery": {
        "en": "When is the delivery?",
        "kn_latin": "Delivery yaavaga?",
        "kn_script": "ಡೆಲಿವರಿ ಯಾವಾಗ?",
    },
}

KANNADA_DIGITS = str.maketrans("೦೧೨೩೪೫೬೭೮೯", "0123456789")

SEND_COMMANDS = {
    "kalisi",
    "kalsi",
    "kalisu",
    "send",
    "send maadi",
    "send madi",
    "yes",
    "haudu",
    "houdu",
    "ok",
    "okay",
    "ಕಳಿಸಿ",
    "ಕಳ್ಸಿ",
    "ಕಳುಹಿಸಿ",
    "ಹೌದು",
}

_STOP_WORDS = {
    "quotation",
    "quotations",
    "quote",
    "estimate",
    "bill",
    "invoice",
    "kalisbeku",
    "kalissbeku",
    "kalsbeku",
    "kalisi",
    "kalsi",
    "kalisu",
    "kodi",
    "beku",
    "maadi",
    "madi",
    "change",
    "update",
    "send",
    "give",
    "make",
    "prepare",
    "please",
    "pls",
    "for",
    "of",
    "to",
    "a",
    "an",
    "the",
    "and",
    "with",
    "is",
    "are",
    "ಕೊಟೇಶನ್",
    "ಕೋಟೇಶನ್",
    "ಕೋಟ್",
    "ಬಿಲ್",
    "ಕಳಿಸಬೇಕು",
    "ಕಳಿಸಿ",
    "ಕಳ್ಸಿ",
    "ಕಳುಹಿಸಿ",
    "ಕೊಡಿ",
    "ಬೇಕು",
    "ಮಾಡಿ",
    "ದಯವಿಟ್ಟು",
    "ಇದಕ್ಕೆ",
    "ಬದಲಾಯಿಸಿ",
}

_UNIT_WORDS = (
    r"pcs|pieces?|nos?|numbers?|units?|sets?|boxes?|packets?|packs?|kg|kgs|"
    r"liters?|litres?|ಪೀಸ್|ನಂಬರ್|ಸೆಟ್|ಬಾಕ್ಸ್"
)

_TIME_FALLBACK_PATTERNS = [
    r"\b(?:next|this|coming)\s+(?:week|month|monday|tuesday|wednesday|thursday|friday|saturday|sunday)\b",
    r"\b(?:today|tomorrow|day\s+after\s+tomorrow|tonight)\b",
    r"\b(?:naale|naadiddu|ivattu|ee\s+vaara|mundina\s+vaara)\b",
    r"\b(?:monday|tuesday|wednesday|thursday|friday|saturday|sunday)\b",
    r"\b(?:within\s+)?\d+\s+(?:days?|weeks?)(?:\s+alli)?\b",
    r"(?:ನಾಳೆ|ನಾಡಿದ್ದು|ಇವತ್ತು|ಮುಂದಿನ\s+ವಾರ|ಈ\s+ವಾರ|ಸೋಮವಾರ|ಮಂಗಳವಾರ|ಬುಧವಾರ|ಗುರುವಾರ|ಶುಕ್ರವಾರ|ಶನಿವಾರ|ಭಾನುವಾರ)",
]

_DELIVERY_BOUNDARY = (
    r"(?=(?:,|;|\.|(?:\b(?:rate|price|cost|amount|qty|quantity|quotation|quote)\b)"
    r"|(?:ರೇಟ್|ಬೆಲೆ|ದರ|ಕೊಟೇಶನ್|ಕೋಟೇಶನ್)|$))"
)


@dataclass
class ParseResult:
    """Structured outcome of parsing or correcting a quotation request."""

    fields: dict[str, Any]
    missing_fields: list[str]
    missing_field: str | None
    follow_up_question: dict[str, str] | None
    is_complete: bool
    updated_field: str | None = None
    correction_note: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "fields": self.fields,
            "missing_fields": self.missing_fields,
            "missing_field": self.missing_field,
            "follow_up_question": self.follow_up_question,
            "is_complete": self.is_complete,
            "updated_field": self.updated_field,
            "correction_note": self.correction_note,
        }


def normalize_text(text: str) -> str:
    """Normalize Kannada numerals and whitespace."""
    translated = text.translate(KANNADA_DIGITS)
    return re.sub(r"\s+", " ", translated).strip()


def is_send_command(text: str) -> bool:
    """Return True if the utterance is a confirmation to send ('kalisi')."""
    cleaned = re.sub(r"[.,!?।]+", "", normalize_text(text)).strip().lower()
    return cleaned in SEND_COMMANDS


def _parse_number(raw: str) -> int | float | None:
    """Parse an Indian/Western comma-separated numeric string without guessing."""
    cleaned = raw.replace(",", "").strip()
    if not cleaned:
        return None
    try:
        value = float(cleaned)
    except ValueError:
        return None
    if value <= 0:
        return None
    return int(value) if value.is_integer() else round(value, 2)


def _clean_value(value: str) -> str:
    """Strip edge punctuation and excess whitespace from an extracted string."""
    cleaned = re.sub(r"^[\s,.;:\-]+|[\s,.;:\-]+$", "", value)
    return re.sub(r"\s+", " ", cleaned).strip()


def _strip_dative_suffix(value: str) -> str:
    """Remove Kanglish or Kannada dative suffixes like '-ge', 'ge', 'ಕ್ಕೆ'."""
    text = _clean_value(value)
    text = re.sub(r"-(?:ge|ige|kke)\b", "", text, flags=re.IGNORECASE)
    # Only strip bare 'ge'/'ige' when preceded by a space (not inside words like "tomorrow")
    text = re.sub(r"(?<=\s)(?:ge|ige|avarige|avarge|avrige)\b", "", text, flags=re.IGNORECASE)
    text = re.sub(r"\s+(?:avarige|avarge|avrige)\b", "", text, flags=re.IGNORECASE)
    text = re.sub(r"(?:\s*(?:ಅವರಿಗೆ|ಅವ್ರಿಗೆ|ಗೆ|ಕ್ಕೆ))$", "", text)
    return _clean_value(text)


def _remove_span(text: str, start: int, end: int) -> str:
    """Remove a matched substring span safely without merging adjacent tokens."""
    left = text[:start].rstrip()
    right = text[end:].lstrip()
    if left and right:
        return f"{left} {right}"
    return left or right


def _extract_delivery(text: str) -> tuple[str | None, str]:
    """Extract delivery timing and return (delivery, remaining_text)."""
    explicit_pattern = re.compile(
        r"(?:^|[\s,])(?:delivery|delivry|dispatch|ಡೆಲಿವರಿ|ಡಿಲಿವರಿ)\s*"
        r"(?:(?:is|on|by|date|to|:|-) )?"
        + r"(.+?)"
        + _DELIVERY_BOUNDARY,
        flags=re.IGNORECASE,
    )
    match = explicit_pattern.search(text)
    if match:
        raw_delivery = _clean_value(match.group(1))
        raw_delivery = re.sub(
            r"\b(?:change\s+maadi|update\s+maadi|maadi|madi|ಬದಲಾಯಿಸಿ|ಮಾಡಿ)\b.*$",
            "",
            raw_delivery,
            flags=re.IGNORECASE,
        )
        delivery = _strip_dative_suffix(raw_delivery)
        if delivery:
            return delivery, _remove_span(text, match.start(), match.end())

    for pattern in _TIME_FALLBACK_PATTERNS:
        fallback_match = re.search(pattern, text, flags=re.IGNORECASE)
        if fallback_match:
            delivery = _strip_dative_suffix(fallback_match.group(0))
            if delivery:
                return delivery, _remove_span(text, fallback_match.start(), fallback_match.end())

    return None, text


def _extract_rate(text: str) -> tuple[int | float | None, str]:
    """Extract unit rate and return (rate, remaining_text)."""
    patterns = [
        re.compile(
            r"(?:^|[\s,])(?:rate|price|cost|each|per\s*(?:piece|pc|unit|item)|"
            r"ರೇಟ್|ಬೆಲೆ|ದರ|ಒಂದಕ್ಕೆ|ಪ್ರತಿ)\s*"
            r"(?:is|of|at|to|:|-)?\s*(?:₹|rs\.?|inr)?\s*"
            r"(\d[\d,]*(?:\.\d{1,2})?)\s*(?:rs\.?|rupees?|inr|ರೂಪಾಯಿ|ರೂ\.?)?",
            flags=re.IGNORECASE,
        ),
        re.compile(
            r"(?:₹|rs\.?|inr)\s*(\d[\d,]*(?:\.\d{1,2})?)"
            r"(?:\s*(?:each|per\s*(?:piece|pc|unit)))?",
            flags=re.IGNORECASE,
        ),
        re.compile(
            r"(\d[\d,]*(?:\.\d{1,2})?)\s*(?:rs\.?|rupees?|inr|ರೂಪಾಯಿ|ರೂ\.?)"
            r"(?:\s*(?:each|per\s*(?:piece|pc|unit)|ge|ಗೆ))?",
            flags=re.IGNORECASE,
        ),
    ]
    for pattern in patterns:
        match = pattern.search(text)
        if match:
            rate = _parse_number(match.group(1))
            if rate is not None:
                return rate, _remove_span(text, match.start(), match.end())
    return None, text


def _extract_customer(text: str) -> tuple[str | None, str]:
    """Extract customer/recipient name and return (customer, remaining_text)."""
    explicit_pattern = re.compile(
        r"(?:^|[\s,])(?:customer|client|party)\s*(?:name)?\s*[:\-]?\s*"
        r"([A-Za-z\u0C80-\u0CFF][A-Za-z\u0C80-\u0CFF\s.&'-]{0,50}?)"
        r"(?=(?:,|;|\.|(?:\s+\d)|(?:\s+(?:avarige|avarge|avrige|ge|quotation|quote|ಅವರಿಗೆ|ಗೆ|ಕೊಟೇಶನ್))|$))",
        flags=re.IGNORECASE,
    )
    match = explicit_pattern.search(text)
    if match:
        customer = _clean_value(match.group(1))
        if customer:
            return customer, _remove_span(text, match.start(), match.end())

    dative_patterns = [
        re.compile(
            r"^([A-Za-z\u0C80-\u0CFF][A-Za-z\u0C80-\u0CFF\s.&'-]{0,50}?)\s+"
            r"(?:avarige|avarge|avrige|avarig|avaru\s+ge|avru\s+ge)(?=\s|,|\.|$)",
            flags=re.IGNORECASE,
        ),
        re.compile(
            r"^([A-Za-z\u0C80-\u0CFF][A-Za-z\u0C80-\u0CFF\s.&'-]{0,50}?)\s+"
            r"(?:ಅವರಿಗೆ|ಅವ್ರಿಗೆ)(?=\s|,|\.|$)"
        ),
        re.compile(
            r"^([A-Za-z\u0C80-\u0CFF][A-Za-z\u0C80-\u0CFF\s.&'-]{0,50}?)"
            r"(?:\s*-\s*ge|\s+(?:ge|ige))(?=\s|,|\.|$)",
            flags=re.IGNORECASE,
        ),
        re.compile(
            r"^([\u0C80-\u0CFF][A-Za-z\u0C80-\u0CFF\s.&'-]{0,50}?)"
            r"(?:\s+ಗೆ|ಗೆ)(?=\s|,|\.|$)"
        ),
    ]
    for pattern in dative_patterns:
        match = pattern.search(text)
        if match:
            customer = _clean_value(match.group(1))
            customer = re.sub(
                r"^(?:please|pls|send|give|to)\s+", "", customer, flags=re.IGNORECASE
            )
            if customer:
                return customer, _remove_span(text, match.start(), match.end())

    return None, text


def _extract_quantity(text: str) -> tuple[int | None, str]:
    """Extract numeric quantity and return (quantity, remaining_text)."""
    unit_pattern = re.compile(
        rf"(?:^|\s)(\d[\d,]*)\s*(?:{_UNIT_WORDS})(?=\s|,|\.|$)",
        flags=re.IGNORECASE,
    )
    match = unit_pattern.search(text)
    if match:
        qty = _parse_number(match.group(1))
        if qty is not None:
            return int(qty), _remove_span(text, match.start(), match.end())

    bare_pattern = re.compile(r"(?:^|\s)(\d[\d,]*)(?=\s+[A-Za-z0-9\u0C80-\u0CFF]|\s*$)")
    match = bare_pattern.search(text)
    if match:
        qty = _parse_number(match.group(1))
        if qty is not None:
            return int(qty), _remove_span(text, match.start(), match.end())

    return None, text


def _extract_product(text: str) -> str | None:
    """Clean remaining tokens into a product name."""
    cleaned = re.sub(r"[,.;:!?।]+", " ", text)
    tokens = []
    for token in cleaned.split():
        lowered = token.lower()
        if lowered in _STOP_WORDS or token in _STOP_WORDS:
            continue
        if lowered in {"ge", "ige", "avarige", "ಗೆ", "ಅವರಿಗೆ"}:
            continue
        tokens.append(token)
    product = " ".join(tokens).strip()
    return product or None


def compute_total(quantity: int | float | None, rate: int | float | None) -> int | float | None:
    """Compute total only when both quantity and rate are explicitly present."""
    if quantity is None or rate is None:
        return None
    total = quantity * rate
    if isinstance(total, float) and total.is_integer():
        return int(total)
    return round(total, 2) if isinstance(total, float) else total


def build_parse_result(
    fields: dict[str, Any],
    updated_field: str | None = None,
    correction_note: str | None = None,
) -> ParseResult:
    """Recompute total, detect missing fields, and build follow-up prompt."""
    normalized_fields = {
        "customer": fields.get("customer") or None,
        "product": fields.get("product") or None,
        "quantity": fields.get("quantity"),
        "rate": fields.get("rate"),
        "delivery": fields.get("delivery") or None,
        "total": compute_total(fields.get("quantity"), fields.get("rate")),
    }
    missing = [name for name in FIELD_ORDER if normalized_fields.get(name) in (None, "")]
    first_missing = missing[0] if missing else None
    question = MISSING_QUESTIONS[first_missing] if first_missing else None
    return ParseResult(
        fields=normalized_fields,
        missing_fields=missing,
        missing_field=first_missing,
        follow_up_question=question,
        is_complete=len(missing) == 0,
        updated_field=updated_field,
        correction_note=correction_note,
    )


def parse_quotation_text(text: str) -> ParseResult:
    """Parse a Kanglish or Kannada script utterance into quotation fields."""
    working = normalize_text(text)
    if not working:
        return build_parse_result({})

    delivery, working = _extract_delivery(working)
    rate, working = _extract_rate(working)
    customer, working = _extract_customer(working)
    quantity, working = _extract_quantity(working)
    product = _extract_product(working)

    fields = {
        "customer": customer,
        "product": product,
        "quantity": quantity,
        "rate": rate,
        "delivery": delivery,
    }
    return build_parse_result(fields)


def _clean_correction_phrase(text: str) -> str:
    """Strip common correction verbs and connectors from a single-field update."""
    cleaned = normalize_text(text)
    cleaned = re.sub(
        r"\b(?:change\s+maadi|change\s+madi|update\s+maadi|update\s+madi|"
        r"set\s+maadi|maadi|madi|change\s+to|change|update|make\s+it|set\s+to)\b",
        " ",
        cleaned,
        flags=re.IGNORECASE,
    )
    cleaned = re.sub(r"(?:ಬದಲಾಯಿಸಿ|ಮಾಡಿ|ಹಾಕಿ)", " ", cleaned)
    return _strip_dative_suffix(cleaned)


def _detect_correction_target(text: str) -> tuple[str | None, str]:
    """Identify which single field a correction refers to and return (field, remainder)."""
    field_aliases = [
        ("delivery", r"(?:delivery|delivry|dispatch|ಡೆಲಿವರಿ|ಡಿಲಿವರಿ)"),
        ("rate", r"(?:rate|price|cost|ದರ|ಬೆಲೆ|ರೇಟ್)"),
        ("quantity", r"(?:quantity|qty|count|pieces|pcs|ಪೀಸ್|ಎಷ್ಟು|ಸಂಖ್ಯೆ)"),
        ("customer", r"(?:customer|client|party|name|ಕಸ್ಟಮರ್|ಹೆಸರು)"),
        ("product", r"(?:product|item|goods|model|ಪ್ರಾಡಕ್ಟ್|ವಸ್ತು)"),
    ]
    for field_name, alias_pattern in field_aliases:
        pattern = re.compile(
            rf"(?:^|\s){alias_pattern}(?:\s*(?:is|to|as|:|-)\s*|\s+)(.+)$",
            flags=re.IGNORECASE,
        )
        match = pattern.search(text)
        if match:
            return field_name, match.group(1)

        reverse_pattern = re.compile(
            rf"^(.+?)\s+{alias_pattern}(?=\s|,|\.|$)",
            flags=re.IGNORECASE,
        )
        rev_match = reverse_pattern.search(text)
        if rev_match:
            return field_name, rev_match.group(1)

    return None, text


def apply_correction(
    current_fields: dict[str, Any],
    correction_text: str,
    target_field: str | None = None,
) -> ParseResult:
    """Update exactly one field based on a spoken or typed correction."""
    updated = dict(current_fields)
    raw = normalize_text(correction_text)
    if not raw:
        return build_parse_result(updated, correction_note="Empty correction received.")

    detected_field, remainder = _detect_correction_target(raw)
    chosen_field = detected_field or target_field

    if chosen_field is None:
        # Infer safely if the user gave only an unmistakable currency/time phrase
        delivery_val, _ = _extract_delivery(raw)
        rate_val, _ = _extract_rate(raw)
        if rate_val is not None:
            chosen_field = "rate"
            remainder = raw
        elif delivery_val is not None:
            chosen_field = "delivery"
            remainder = raw
        else:
            return build_parse_result(
                updated,
                correction_note=(
                    "Could not tell which field to update. Try 'delivery Friday-ge change maadi' "
                    "or 'rate 9000 maadi'."
                ),
            )

    cleaned_value = _clean_correction_phrase(remainder)

    if chosen_field == "quantity":
        num_match = re.search(r"(\d[\d,]*)", cleaned_value)
        qty = _parse_number(num_match.group(1)) if num_match else None
        if qty is None:
            return build_parse_result(
                updated,
                correction_note="Please say a valid number for quantity.",
            )
        updated["quantity"] = int(qty)

    elif chosen_field == "rate":
        num_match = re.search(r"(\d[\d,]*(?:\.\d{1,2})?)", cleaned_value)
        rate = _parse_number(num_match.group(1)) if num_match else None
        if rate is None:
            return build_parse_result(
                updated,
                correction_note="Please say a valid number for rate.",
            )
        updated["rate"] = rate

    elif chosen_field == "delivery":
        val = re.sub(r"^(?:to|on|by|for)\s+", "", cleaned_value, flags=re.IGNORECASE)
        val = _clean_value(val)
        if not val:
            return build_parse_result(
                updated,
                correction_note="Please say the delivery time, for example 'Friday' or 'next week'.",
            )
        updated["delivery"] = val

    elif chosen_field == "customer":
        val = re.sub(r"^(?:to|for)\s+", "", cleaned_value, flags=re.IGNORECASE)
        val = _clean_value(val)
        if not val:
            return build_parse_result(
                updated,
                correction_note="Please say the customer name.",
            )
        updated["customer"] = val

    elif chosen_field == "product":
        val = re.sub(r"^(?:to|for)\s+", "", cleaned_value, flags=re.IGNORECASE)
        val = _extract_product(val) or _clean_value(val)
        if not val:
            return build_parse_result(
                updated,
                correction_note="Please say the product name.",
            )
        updated["product"] = val

    return build_parse_result(
        updated,
        updated_field=chosen_field,
        correction_note=f"Updated {chosen_field}.",
    )
