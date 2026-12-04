"""Prepare patient-friendly CBC exports without internal OCR metadata."""

import csv
import io
import json
import re


PUBLIC_COLUMNS = [
    "Test name",
    "Your result",
    "Lab's reference range",
    "What this means",
]


def _confidence_percent(value):
    if value is None:
        return None
    try:
        score = float(str(value).strip().replace("%", ""))
        if score <= 1:
            score *= 100
        return score if 0 <= score <= 100 else None
    except (TypeError, ValueError):
        return None


def _with_unit(value, unit):
    value = str(value or "Not available").strip()
    unit = str(unit or "").strip()
    if value.lower() in {"not detected", "not available", "none", "unavailable"}:
        return value
    if not unit or unit.lower() in {"not detected", "none", "unavailable"}:
        return value
    return f"{value} {unit}"


def _plain_comparison(record):
    confidence = _confidence_percent(record.get("OCR confidence"))
    reference = str(record.get("Reference range", "")).strip()
    comparison = str(record.get("Printed-range comparison", "")).strip()

    # Do not present a mathematical comparison as reliable when OCR is unclear.
    if confidence is None or confidence < 90:
        return "Please check the original report"

    if not reference or reference.lower() in {"not detected", "none", "unavailable"}:
        return "Lab's range was not found"

    mapping = {
        "Within printed range": "Within the lab's range",
        "Below printed range": "Below the lab's range",
        "Above printed range": "Above the lab's range",
        "Reference range unavailable": "Lab's range was not found",
        "Cannot compare - manual review": "Please check the original report",
    }
    return mapping.get(comparison, "Please check the original report")


def to_user_friendly_records(records):
    """Return only the four fields useful to a non-technical reader."""
    friendly = []
    for record in records or []:
        unit = record.get("Unit", "")
        friendly.append({
            "Test name": str(record.get("Test") or "Not identified"),
            "Your result": _with_unit(record.get("Result"), unit),
            "Lab's reference range": _with_unit(
                record.get("Reference range"), unit
            ),
            "What this means": _plain_comparison(record),
        })
    return friendly


def make_csv(records):
    """Create an Excel-friendly CSV containing only patient-friendly fields."""
    friendly = to_user_friendly_records(records)
    if not friendly:
        return ""
    buffer = io.StringIO(newline="")
    writer = csv.DictWriter(buffer, fieldnames=PUBLIC_COLUMNS, extrasaction="ignore")
    writer.writeheader()
    writer.writerows(friendly)
    # UTF-8 BOM improves opening non-ASCII content in spreadsheet software.
    return "\ufeff" + buffer.getvalue()


def make_json(records, summary=""):
    """Create a readable JSON export without OCR or internal model metadata."""
    payload = {
        "report_type": "CBC",
        "report_summary": re.sub(r"\s+", " ", str(summary or "")).strip(),
        "results": to_user_friendly_records(records),
    }
    return json.dumps(payload, ensure_ascii=False, indent=2)
