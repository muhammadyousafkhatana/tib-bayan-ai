
import re
from decimal import Decimal, InvalidOperation


RANGE_PATTERN = re.compile(
    r"^\s*(?P<low>-?\d[\d,]*(?:\.\d+)?)"
    r"\s*(?:-|–|—|to)\s*"
    r"(?P<high>-?\d[\d,]*(?:\.\d+)?)\s*$",
    re.IGNORECASE
)


def parse_number(value):
    """Convert a plain numerical result into Decimal."""

    if value is None:
        return None

    value = str(value).strip().replace(",", "")

    # Qualified results such as <5 or >100 need manual review.
    if not re.fullmatch(r"[+-]?\d+(?:\.\d+)?", value):
        return None

    try:
        return Decimal(value)
    except InvalidOperation:
        return None


def parse_reference_range(value):
    """Extract lower and upper limits from the printed range."""

    if not value or str(value).lower() in (
        "not detected",
        "none",
        "unavailable"
    ):
        return None

    match = RANGE_PATTERN.fullmatch(str(value))

    if not match:
        return None

    try:
        low = Decimal(match.group("low").replace(",", ""))
        high = Decimal(match.group("high").replace(",", ""))

        if low > high:
            return None

        return low, high

    except InvalidOperation:
        return None


def parse_confidence(value):
    """Convert OCR confidence into a percentage."""

    if value is None:
        return None

    try:
        if isinstance(value, (int, float)):
            score = float(value)
        else:
            match = re.search(r"\d+(?:\.\d+)?", str(value))

            if not match:
                return None

            score = float(match.group())

            if "%" not in str(value) and score <= 1:
                score *= 100

        if 0 <= score <= 100:
            return score

    except (TypeError, ValueError):
        pass

    return None


def add_range_comparison(records, confidence_threshold=90):
    """
    Compare numerical results with ranges printed on the report.

    This function does not diagnose or interpret medical conditions.
    """

    validated_records = []

    for record in records:

        result = dict(record)

        numerical_result = parse_number(
            result.get("Result")
        )

        reference = parse_reference_range(
            result.get("Reference range")
        )

        confidence = parse_confidence(
            result.get("OCR confidence")
        )

        # Mathematical comparison against the report's own range.
        if numerical_result is None:

            comparison = "Cannot compare - manual review"

        elif reference is None:

            comparison = "Reference range unavailable"

        else:

            low, high = reference

            if numerical_result < low:
                comparison = "Below printed range"

            elif numerical_result > high:
                comparison = "Above printed range"

            else:
                comparison = "Within printed range"

        # Verification guidance is separate from the comparison.
        if confidence is None:
            verification = "Verify OCR manually"

        elif confidence < confidence_threshold:
            verification = "Low OCR confidence - verify original"

        elif comparison in (
            "Below printed range",
            "Above printed range"
        ):
            verification = "Review with healthcare professional"

        elif comparison != "Within printed range":
            verification = "Manual verification required"

        else:
            verification = "Verify against original report"

        result["Printed-range comparison"] = comparison
        result["Verification"] = verification

        validated_records.append(result)

    return validated_records
