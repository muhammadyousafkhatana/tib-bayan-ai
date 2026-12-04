"""Conservative printed-prescription OCR and exact generic-formulation matching.

This module transcribes visible prescription details. It never calculates,
recommends, or changes a patient's dose. A DRAP reference is shown only when
generic ingredient + strength + dosage form match a curated source record.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CATALOG_PATH = ROOT / "data" / "medicine_catalog.json"

# Generic names only. Brand-name guessing is deliberately not enabled.
GENERIC_ALIASES = {
    "amoxicillin": ("amoxicillin", "amoxycillin"),
    "paracetamol": ("paracetamol", "acetaminophen"),
    "azithromycin": ("azithromycin",),
    "ibuprofen": ("ibuprofen",),
    "omeprazole": ("omeprazole",),
}

STRENGTH_RE = re.compile(
    r"(?<![A-Za-z0-9])(?P<strength>\d+(?:\.\d+)?\s*(?:mg|mcg|µg|ug|g|ml|iu|units?)"
    r"(?:\s*/\s*\d+(?:\.\d+)?\s*(?:ml|l|g))?)(?![A-Za-z])",
    re.IGNORECASE,
)

FORM_PATTERNS = [
    ("tablet", re.compile(r"\b(?:tab|tabs|tablet|tablets)\b", re.I)),
    ("hard capsule", re.compile(r"\b(?:cap|caps|capsule|capsules)\b", re.I)),
    ("oral suspension", re.compile(r"\b(?:syp|syrup|susp|suspension|oral suspension)\b", re.I)),
    ("injection", re.compile(r"\b(?:inj|injection|vial|ampoule|amp)\b", re.I)),
    ("drops", re.compile(r"\b(?:drops|drop)\b", re.I)),
    ("cream", re.compile(r"\bcream\b", re.I)),
    ("ointment", re.compile(r"\bointment|oint\b", re.I)),
    ("inhaler", re.compile(r"\binhaler|inhalation\b", re.I)),
]

DIRECTION_RE = re.compile(
    r"(?:\b(?:OD|BD|BID|TDS|TID|QID|QDS|HS|SOS|PRN|STAT|AC|PC|PO|IM|IV)\b"
    r"|\b\d+\s*[-–+]\s*\d+\s*[-–+]\s*\d+\b"
    r"|\b(?:once|twice|three times|four times)\s+(?:daily|a day)\b"
    r"|\b(?:daily|at night|morning|evening|before food|after food|with food)\b"
    r"|\bfor\s+\d+\s*(?:days?|weeks?)\b"
    r"|\b\d+\s*(?:days?|weeks?)\b)",
    re.IGNORECASE,
)

STOP_PREFIX = re.compile(
    r"\b(?:tab(?:let)?s?|cap(?:sule)?s?|syp|syrup|suspension|inj(?:ection)?|"
    r"take|dose|medicine|medication|rx|prescription|no|sr|mr|od|bd|bid|tds|tid|"
    r"qid|hs|sos|prn|stat|ac|pc)\b",
    re.IGNORECASE,
)


def _text_and_confidence(ocr_items):
    lines = []
    for item in ocr_items or []:
        if isinstance(item, dict):
            text = str(item.get("text", "")).strip()
            confidence = item.get("confidence")
        else:
            text = str(item).strip()
            confidence = None
        if text:
            lines.append({"text": text, "confidence": confidence})
    return lines


def _normalise(value):
    return re.sub(r"[^a-z0-9]+", "", str(value or "").lower())


def _canonical_strength(value):
    value = str(value or "").lower().replace("μ", "µ")
    value = re.sub(r"\s+", "", value)
    value = value.replace("ug", "mcg")
    return value


def _canonical_form(text):
    for form, pattern in FORM_PATTERNS:
        if pattern.search(text or ""):
            return form
    return None


def _find_generic(text):
    lowered = (text or "").lower()
    for generic, aliases in GENERIC_ALIASES.items():
        for alias in aliases:
            if re.search(r"(?<![a-z])" + re.escape(alias) + r"(?![a-z])", lowered):
                return generic
    return None


def _ocr_percent(value):
    if value is None:
        return None
    try:
        number = float(value)
        return number * 100 if number <= 1 else number
    except (TypeError, ValueError):
        return None


def _looks_like_direction(line):
    return bool(DIRECTION_RE.search(line or ""))


def load_medicine_catalog(path=None):
    """Load curated generic-formulation references. Empty catalog is valid."""
    selected = Path(path) if path else CATALOG_PATH
    if not selected.exists():
        return []
    with selected.open("r", encoding="utf-8") as file:
        catalog = json.load(file)
    if not isinstance(catalog, list):
        raise ValueError("Medicine catalogue must be a JSON list.")

    seen = set()
    required = {
        "id", "generic_name", "strength", "dosage_form", "approved_uses",
        "source_title", "source_url", "source_organization", "review_status",
    }
    for record in catalog:
        missing = required - set(record)
        if missing:
            raise ValueError(f"Medicine record is missing fields: {sorted(missing)}")
        if record["id"] in seen:
            raise ValueError(f"Duplicate medicine catalogue ID: {record['id']}")
        if not str(record["source_url"]).startswith("https://"):
            raise ValueError(f"Medicine record has a non-HTTPS source: {record['id']}")
        seen.add(record["id"])
    return catalog


def _extract_candidate_name(context, strength_match):
    prefix = context[:strength_match.start()]
    prefix = re.sub(r"^[\s\d.)#:-]+", "", prefix)
    prefix = STOP_PREFIX.sub(" ", prefix)
    prefix = re.sub(r"\s+", " ", prefix).strip(" .,:;-/")
    # Keep at most the last four words to avoid swallowing headings.
    tokens = prefix.split()
    if not tokens:
        return None
    candidate = " ".join(tokens[-4:]).strip()
    if len(candidate) < 3 or not re.search(r"[A-Za-z]", candidate):
        return None
    # Avoid capturing direction phrases or section headings as a drug name.
    if _looks_like_direction(candidate):
        return None
    return candidate


def parse_prescription_ocr(ocr_items):
    """Extract probable medicine entries and verbatim nearby directions.

    OCR confidence is used only to flag manual verification; it is not exposed
    as a clinical certainty score. Handwriting is not supported by this parser.
    """
    lines = _text_and_confidence(ocr_items)
    candidates = []
    seen = set()

    for index, current in enumerate(lines):
        # Use a small local text window to handle OCR that splits a medicine
        # name, strength, and dosage form across adjacent lines.
        start = max(0, index - 1)
        end = min(len(lines), index + 4)
        window_lines = lines[start:end]
        context = " ".join(row["text"] for row in window_lines)
        strength_match = STRENGTH_RE.search(context)
        if not strength_match:
            continue

        generic = _find_generic(context)
        form = _canonical_form(context)
        medicine_name = generic.title() if generic else _extract_candidate_name(context, strength_match)
        if not medicine_name:
            continue

        strength = _canonical_strength(strength_match.group("strength"))
        key = (_normalise(medicine_name), strength, form or "")
        if key in seen:
            continue

        direction_lines = []
        for row in window_lines:
            if _looks_like_direction(row["text"]):
                direction_lines.append(row["text"])
        # Include same-line residual directions if they occur after strength.
        residual = context[strength_match.end():].strip(" ,;:-")
        if residual and _looks_like_direction(residual):
            direction_lines.append(residual)
        directions = list(dict.fromkeys(direction_lines))

        confidence_values = [
            _ocr_percent(row.get("confidence"))
            for row in window_lines
            if row.get("confidence") is not None
        ]
        confidence = min(confidence_values) if confidence_values else None

        candidates.append({
            "medicine_text": medicine_name,
            "generic_name": generic,
            "strength_seen": strength,
            "dosage_form_seen": form or "Not confidently read",
            "directions_read_verbatim": " ; ".join(directions) if directions else "Not confidently read",
            "needs_manual_check": confidence is None or confidence < 90 or not directions,
            "ocr_confidence_internal": confidence,
            "match_status": "Not matched yet",
            "matched_reference": None,
        })
        seen.add(key)

    return candidates


def match_catalog_record(candidate, catalog=None):
    """Require exact generic ingredient + strength + dosage form match."""
    catalog = catalog if catalog is not None else load_medicine_catalog()
    generic = _normalise(candidate.get("generic_name"))
    strength = _canonical_strength(candidate.get("strength_seen"))
    form = _normalise(candidate.get("dosage_form_seen"))
    if not generic or not strength or not form or form == _normalise("Not confidently read"):
        return None

    matches = []
    for record in catalog:
        if _normalise(record.get("generic_name")) != generic:
            continue
        if _canonical_strength(record.get("strength")) != strength:
            continue
        if _normalise(record.get("dosage_form")) != form:
            continue
        matches.append(record)

    # Ambiguous duplicate formulation references are not auto-selected.
    return matches[0] if len(matches) == 1 else None


def analyze_prescription(ocr_items, catalog=None, language="English"):
    """Return safe, plain-language prescription transcription records.

    ``language`` controls the general-use description only. Prescriber
    directions remain verbatim OCR text and are never interpreted as advice.
    """
    selected_catalog = catalog if catalog is not None else load_medicine_catalog()
    candidates = parse_prescription_ocr(ocr_items)
    results = []
    use_field = {
        "English": "approved_uses",
        "Urdu": "approved_uses_ur",
        "Roman Urdu": "approved_uses_roman_urdu",
    }.get(language, "approved_uses")

    for candidate in candidates:
        record = match_catalog_record(candidate, selected_catalog)
        item = {
            "Medicine read from prescription": candidate["medicine_text"],
            "Strength read": candidate["strength_seen"],
            "Form read": candidate["dosage_form_seen"],
            "Directions written on prescription": candidate["directions_read_verbatim"],
            "Identification status": "Needs pharmacist confirmation",
            "General use from official information": "Not available: no exact verified reference match.",
            "Source title": "Not available",
            "Source URL": "",
            "Brand verification note": "The medicine identity has not been verified against an exact official record.",
            "Needs manual check": bool(candidate["needs_manual_check"]),
        }

        if record:
            item.update({
                "Identification status": "Generic formulation reference matched",
                "General use from official information": record.get(
                    use_field, record["approved_uses"]
                ),
                "Source title": record["source_title"],
                "Source URL": record["source_url"],
                "Brand verification note": (
                    "The generic ingredient, strength and form match a DRAP SmPC reference. "
                    "This does not confirm the prescription brand or explain why it was prescribed to this patient."
                ),
                "DRAP reference review status": record["review_status"],
            })

        if item["Directions written on prescription"] != "Not confidently read":
            item["Direction safety note"] = (
                "This is an OCR transcription only. Confirm the exact dose, timing and duration "
                "with the prescribing doctor or pharmacist before taking the medicine."
            )
        else:
            item["Direction safety note"] = (
                "Directions could not be read clearly. Do not guess; ask the prescriber or pharmacist."
            )

        results.append(item)

    return results
