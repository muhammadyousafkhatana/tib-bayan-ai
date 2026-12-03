
import re


def sanitize_external_text(text):
    """Redact common personal identifiers before external AI requests."""

    if not isinstance(text, str):
        return ""

    text = text.strip()

    # Email addresses
    text = re.sub(
        r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b",
        "[REDACTED EMAIL]",
        text
    )

    # Pakistani CNIC format, with or without hyphens
    text = re.sub(
        r"(?<!\d)\d{5}-?\d{7}-?\d(?!\d)",
        "[REDACTED CNIC]",
        text
    )

    # Common Pakistani mobile numbers
    text = re.sub(
        r"(?<!\d)(?:\+92|0092|0)?3\d{2}[\s-]?\d{7}(?!\d)",
        "[REDACTED PHONE]",
        text
    )

    # Clearly labelled identity fields
    text = re.sub(
        r"(?i)\b(?:patient\s*(?:name|id|number)|"
        r"mrn|medical\s*record\s*(?:no|number)|"
        r"cnic|address|contact\s*number)\s*[:=#]\s*"
        r"[^,\n;|]+",
        "[REDACTED PERSONAL INFORMATION]",
        text
    )

    return text
