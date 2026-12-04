"""Conservative printed-prescription reading and DRAP catalogue matching.

- Supports local curated records plus products imported from an official DRAP CSV.
- Matches only exact product/generic identity + strength + dosage form.
- Expands selected common printed abbreviations as *possible meanings*, never
  as instructions to follow. Ambiguous abbreviations are explicitly flagged.
- Does not calculate, recommend, or change any medication dose.
- Handwriting is not claimed to be supported by the current PaddleOCR pipeline.
"""
from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
CURATED_CATALOG_PATH = ROOT / "data" / "medicine_catalog_curated.json"
LEGACY_CATALOG_PATH = ROOT / "data" / "medicine_catalog.json"
DRAP_CATALOG_PATH = ROOT / "data" / "drap_smpc_catalog.json"
BRAND_ADDITIONS_PATH = ROOT / "data" / "medicine_catalog_brand_additions.json"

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
    ("oral suspension", re.compile(r"\b(?:syp|syrup|susp|suspension|oral\s+suspension)\b", re.I)),
    ("hard capsule", re.compile(r"(?<![A-Za-z])(?:cap|caps|capsule|capsules|hard\s+capsule)\b", re.I)),
    ("tablet", re.compile(r"(?<![A-Za-z])(?:tab|tabs|tablet|tablets|film[- ]coated\s+tablet)\b", re.I)),
    ("injection", re.compile(r"\b(?:inj|injection|vial|ampoule|amp)\b", re.I)),
    ("oral solution", re.compile(r"\b(?:oral\s+solution|solution)\b", re.I)),
    ("drops", re.compile(r"\b(?:eye\s+drops|ear\s+drops|drops|drop|gtt)\b", re.I)),
    ("cream", re.compile(r"\bcream\b", re.I)),
    ("ointment", re.compile(r"\b(?:ointment|oint|ung)\b", re.I)),
    ("inhaler", re.compile(r"\b(?:inhaler|inhalation)\b", re.I)),
    ("nasal spray", re.compile(r"\b(?:nasal\s+spray|spray)\b", re.I)),
    ("suppository", re.compile(r"\bsuppositor(?:y|ies)\b", re.I)),
    ("powder", re.compile(r"\bpowder\b", re.I)),
    ("sachet", re.compile(r"\bsachet\b", re.I)),
]

DIRECTION_RE = re.compile(
    r"(?:\b(?:OD|BD|BID|TDS|TID|QID|QDS|HS|SOS|PRN|STAT|AC|PC|PO|IM|IV|SC|SQ|SL|GTT|UNG)\b"
    r"|\b\d+\s*[-–+]\s*\d+\s*[-–+]\s*\d+\b"
    r"|\b(?:once|twice|three times|four times)\s+(?:daily|a day)\b"
    r"|\b(?:daily|at night|morning|evening|before food|after food|with food|before meals?|after meals?|empty stomach)\b"
    r"|\bfor\s+\d+\s*(?:days?|weeks?)\b"
    r"|\b\d+\s*(?:days?|weeks?)\b)",
    re.IGNORECASE,
)

STOP_PREFIX = re.compile(
    r"\b(?:tab(?:let)?s?|cap(?:sule)?s?|syp|syrup|suspension|inj(?:ection)?|"
    r"take|dose|medicine|medication|rx|prescription|no|sr|mr|od|bd|bid|tds|tid|"
    r"qid|qds|hs|sos|prn|stat|ac|pc|po|im|iv|sc|sq|sl)\b",
    re.IGNORECASE,
)

# Meanings are presented as possible expansions, not operational dosing advice.
# OD/QD are deliberately ambiguous: OD can also mean the right eye; QD can be
# confused with QID. BD is shown with a confirmation marker as local usage varies.
ABBREVIATIONS = {
    "BID": ("Twice a day", False),
    "TID": ("Three times a day", False),
    "TDS": ("Three times a day", False),
    "QID": ("Four times a day", False),
    "QDS": ("Four times a day", False),
    "HS": ("At bedtime", False),
    "AC": ("Before food / before meals", False),
    "PC": ("After food / after meals", False),
    "PO": ("By mouth", False),
    "IM": ("Into a muscle", False),
    "IV": ("Into a vein", False),
    "SC": ("Under the skin", False),
    "SQ": ("Under the skin", False),
    "SL": ("Under the tongue", False),
    "PRN": ("As needed; the reason and maximum use may not be written", True),
    "SOS": ("If needed; the reason and maximum use may not be written", True),
    "STAT": ("Immediately; confirm the full instruction with the prescriber", True),
    "BD": ("Often used to mean twice a day, but local shorthand can vary", True),
    "OD": ("Ambiguous: may mean once daily or right eye in eye prescriptions", True),
    "QD": ("Ambiguous and easily confused with QID; do not expand automatically", True),
    "GTT": ("Drops; the site and number of drops must be confirmed", True),
    "UNG": ("Ointment; the application site and amount must be confirmed", True),
}


def _normalise(value: Any) -> str:
    return re.sub(r"[^a-z0-9]+", "", str(value or "").lower())


def _canonical_strength(value: Any) -> str:
    value = str(value or "").lower().replace("μ", "µ")
    value = re.sub(r"\s+", "", value)
    return value.replace("ug", "mcg")


def _canonical_form(text: str | None) -> str | None:
    for form, pattern in FORM_PATTERNS:
        if pattern.search(text or ""):
            return form
    return None


def _ocr_percent(value: Any) -> float | None:
    if value is None:
        return None
    try:
        number = float(value)
        return number * 100 if number <= 1 else number
    except (TypeError, ValueError):
        return None


def _text_and_confidence(ocr_items):
    lines = []
    for item in ocr_items or []:
        if isinstance(item, dict):
            text = str(item.get("text", "")).strip()
            confidence = item.get("confidence")
        else:
            text, confidence = str(item).strip(), None
        if text:
            lines.append({"text": text, "confidence": confidence})
    return lines


def load_medicine_catalog(path=None):
    """Load curated and DRAP-imported catalogue records without guessing data."""
    paths = [Path(path)] if path else [CURATED_CATALOG_PATH, BRAND_ADDITIONS_PATH, LEGACY_CATALOG_PATH, DRAP_CATALOG_PATH]
    records, seen = [], set()
    required = {"id", "source_url", "source_organization", "review_status"}
    for selected in paths:
        if not selected.exists():
            continue
        with selected.open("r", encoding="utf-8-sig") as file:
            payload = json.load(file)
        if not isinstance(payload, list):
            raise ValueError(f"Medicine catalogue must be a JSON list: {selected}")
        for record in payload:
            missing = required - set(record)
            if missing:
                raise ValueError(f"Medicine record is missing fields: {sorted(missing)}")
            if record["id"] in seen:
                continue
            if not str(record.get("source_url", "")).startswith("https://"):
                raise ValueError(f"Medicine record has a non-HTTPS source: {record['id']}")
            record.setdefault("generic_name", "")
            record.setdefault("brand_names", [])
            record.setdefault("strength", "")
            record.setdefault("dosage_form", "")
            record.setdefault("approved_uses", "")
            record.setdefault("clinical_review_required", True)
            # Backward-compatible conservative default: imports do not prove
            # the marketed brand or registration relationship.
            record.setdefault("brand_or_registration_confirmed", False)
            records.append(record)
            seen.add(record["id"])
    return records


def _catalog_name_matches(context: str, catalog: list[dict]):
    norm_context = _normalise(context)
    found = []
    for record in catalog:
        aliases = [record.get("generic_name", ""), record.get("product_name", "")]
        aliases += record.get("brand_names", []) or []
        aliases += record.get("brand_aliases", []) or []
        for alias in aliases:
            norm_alias = _normalise(alias)
            if len(norm_alias) >= 4 and norm_alias in norm_context:
                found.append((record, str(alias)))
                break
    # Return only unique record identities. Multiple product aliases are kept
    # separate so exact brand/formulation matching can reject ambiguity later.
    return found


def _find_generic(text: str, catalog: list[dict]):
    lowered = text.lower()
    aliases = []
    for generic, names in GENERIC_ALIASES.items():
        aliases.extend((name, generic) for name in names)
    for record in catalog:
        generic = str(record.get("generic_name") or "").strip()
        if generic:
            aliases.append((generic, generic.lower()))
    aliases.sort(key=lambda x: len(x[0]), reverse=True)
    hits = []
    for alias, canonical in aliases:
        if len(alias) < 4:
            continue
        if re.search(r"(?<![A-Za-z])" + re.escape(alias) + r"(?![A-Za-z])", lowered, re.I):
            hits.append(canonical)
    unique = list(dict.fromkeys(hits))
    return unique[0] if len(unique) == 1 else None


def _extract_candidate_name(context: str, strength_match):
    prefix = context[:strength_match.start()]
    prefix = re.sub(r"^[\s\d.)#:-]+", "", prefix)
    prefix = STOP_PREFIX.sub(" ", prefix)
    prefix = re.sub(r"\s+", " ", prefix).strip(" .,:;-/")
    tokens = prefix.split()
    if not tokens:
        return None
    candidate = " ".join(tokens[-5:]).strip()
    if len(candidate) < 3 or not re.search(r"[A-Za-z]", candidate):
        return None
    if DIRECTION_RE.search(candidate):
        return None
    return candidate


def interpret_prescription_shorthand(text: str) -> dict:
    """Return cautious plain-language expansions for clearly printed tokens."""
    found, seen = [], set()
    for raw in re.findall(r"(?<![A-Za-z])([A-Za-z]{2,4})(?![A-Za-z])", text or ""):
        token = raw.upper()
        if token in ABBREVIATIONS and token not in seen:
            meaning, requires_confirmation = ABBREVIATIONS[token]
            found.append({
                "short_form": token,
                "possible_meaning": meaning,
                "requires_confirmation": requires_confirmation,
            })
            seen.add(token)

    pattern_matches = re.findall(r"(?<!\d)(\d\s*[-+–]\s*\d\s*[-+–]\s*\d)(?!\d)", text or "")
    for pattern in pattern_matches:
        found.append({
            "short_form": re.sub(r"\s+", "", pattern),
            "possible_meaning": (
                "A three-part number pattern was written. Its exact dose units and timing slots "
                "cannot be safely inferred by the app. Ask the pharmacist or prescriber to explain it."
            ),
            "requires_confirmation": True,
        })
    return {
        "items": found,
        "plain_text": "; ".join(
            f"{item['short_form']}: {item['possible_meaning']}" for item in found
        ) if found else "No recognized common short forms found.",
        "requires_confirmation": any(item["requires_confirmation"] for item in found),
    }


def _clean_medicine_name(text: str) -> str | None:
    """Keep a medicine name from its own OCR line; never borrow header text."""
    value = str(text or "").strip()
    value = re.sub(r"^\s*\d{1,2}\s*[.)#:-]?\s*", "", value)
    value = re.sub(
        r"^\s*(?:tab(?:let)?s?|cap(?:sule)?s?|syp|syrup|susp|inj(?:ection)?|rx)\s+",
        "",
        value,
        flags=re.IGNORECASE,
    )
    strength = STRENGTH_RE.search(value)
    if strength:
        value = value[:strength.start()]
    value = re.sub(
        r"\b(?:tablet|tablets|tab|tabs|capsule|capsules|cap|caps|syrup|suspension|susp|injection|inj)\b",
        " ", value, flags=re.IGNORECASE,
    )
    value = re.sub(r"\s+", " ", value).strip(" .,:;-/()[]")
    if not value or not re.search(r"[A-Za-z]{3,}", value):
        return None
    if re.fullmatch(r"(?i)(?:medicine|medication|prescription|patient|doctor|name|age|date|diagnosis|rx)", value):
        return None
    if DIRECTION_RE.search(value):
        return None
    # Avoid pulling a full heading or unrelated preceding words into a drug name.
    tokens = value.split()
    return " ".join(tokens[:4])[:80]


def _line_identity(text: str, catalog: list[dict]):
    """Find an identity only on this OCR line, not an overlapping text window."""
    generic = _find_generic(text, catalog)
    aliases = _catalog_name_matches(text, catalog)
    # Prefer one generic identity; otherwise use a catalog alias only when unique.
    alias_ids = {record.get("id") for record, _ in aliases}
    alias_value = aliases[0][1] if aliases and len(alias_ids) == 1 else None
    alias_record = aliases[0][0] if aliases and len(alias_ids) == 1 else None
    return generic, alias_value, alias_record


def _has_direction(text: str) -> bool:
    return bool(DIRECTION_RE.search(text or ""))


def _exact_catalog_name_matches(candidate_name: str, catalog: list[dict]):
    """Match a cleaned medicine label exactly; avoid matching Panadol Extra as Panadol."""
    target = _normalise(candidate_name)
    if not target:
        return []
    found = []
    for record in catalog:
        aliases = [record.get("product_name", "")]
        aliases += record.get("brand_names", []) or []
        aliases += record.get("brand_aliases", []) or []
        for alias in aliases:
            if alias and target == _normalise(alias):
                found.append((record, str(alias)))
                break
    # When an exact brand is present in both a registry dump and a source-linked
    # product record, prefer the source-linked manufacturer product record.
    source_linked = [
        item for item in found
        if item[0].get("source_type") == "manufacturer_product_information"
    ]
    return source_linked or found


def _looks_like_numbered_medicine_line(text: str) -> bool:
    """A numbered prescription item with a name and strength is a medicine candidate."""
    return bool(re.match(r"^\s*\d{1,2}\s*[.)]\s*\S.+", text or ""))


def _is_non_medicine_heading(text: str) -> bool:
    return bool(re.match(
        r"^\s*(?:diagnosis|vitals?|examination|special tests advised|advice|plan|comments|history|name|age|gender|date|mrn)\s*:?\s*$",
        text or "", re.I
    ))


def _ends_medicine_instruction_section(text: str) -> bool:
    """Stop a medicine block before general advice or a new plan section."""
    return bool(re.match(
        r"^\s*(?:advice|plan(?:\s*&\s*comments)?|special tests advised|follow[- ]?up|next visit|investigations advised)\s*:?\s*$",
        text or "", re.I
    ))


def parse_prescription_ocr(ocr_items, catalog=None):
    """Parse medicine items from a printed prescription.

    A numbered line such as ``1. Augmentin 625mg`` is a valid medicine
    anchor even when the OCR does not capture the dosage form on that line.
    Name, strength and explicit directions are grouped only until the next
    numbered medicine anchor. Unknown names are retained as unverified rows;
    they are never assigned a generic ingredient or indication by guessing.
    """
    catalog = catalog if catalog is not None else load_medicine_catalog()
    lines = _text_and_confidence(ocr_items)
    if not lines:
        return []

    anchors = []
    for index, row in enumerate(lines):
        text = row["text"]
        if _is_non_medicine_heading(text):
            continue

        strength_match = STRENGTH_RE.search(text)
        candidate_name = _clean_medicine_name(text) if strength_match else None

        if not strength_match or not candidate_name:
            # Support a known catalogue name on one line with the strength
            # immediately following, but don't invent an unknown name.
            candidate_name_only = _clean_medicine_name(text)
            exact_hits = _exact_catalog_name_matches(candidate_name_only or "", catalog)
            next_text = " ".join(
                item["text"] for item in lines[index + 1:min(len(lines), index + 3)]
            )
            next_strength = STRENGTH_RE.search(next_text)
            if candidate_name_only and exact_hits and next_strength:
                anchors.append({
                    "index": index,
                    "candidate_name": candidate_name_only,
                    "generic": _find_generic(candidate_name_only, catalog),
                    "alias_record": exact_hits[0][0] if len({x[0]["id"] for x in exact_hits}) == 1 else None,
                    "identity_kind": "catalogue_name_separate_strength",
                })
            continue

        exact_hits = _exact_catalog_name_matches(candidate_name, catalog)
        exact_ids = {item[0]["id"] for item in exact_hits}
        alias_record = exact_hits[0][0] if len(exact_ids) == 1 else None
        generic = _find_generic(candidate_name, catalog)
        numbered = _looks_like_numbered_medicine_line(text)
        explicit_identity = bool(generic or alias_record)

        # Unknown names are retained only when they are numbered prescription
        # items and have a strength on the same OCR line. They remain unmatched.
        explicit_form = bool(_canonical_form(text))
        if not explicit_identity and not (numbered or explicit_form):
            continue

        anchors.append({
            "index": index,
            "candidate_name": candidate_name,
            "generic": generic,
            "alias_record": alias_record,
            "identity_kind": "known" if explicit_identity else "numbered_unverified",
        })

    # A single OCR line must produce no more than one medicine anchor.
    unique = {}
    for anchor in anchors:
        unique.setdefault(anchor["index"], anchor)
    anchors = [unique[i] for i in sorted(unique)]

    results, seen = [], set()
    for position, anchor in enumerate(anchors):
        start = anchor["index"]
        next_anchor = anchors[position + 1]["index"] if position + 1 < len(anchors) else len(lines)
        end = min(next_anchor, start + 7)
        block = lines[start:end]
        block_text = " ".join(item["text"] for item in block)

        # Prefer the strength on the medicine-name line; otherwise inspect
        # only the small bounded block belonging to this anchor.
        strength_match = STRENGTH_RE.search(lines[start]["text"]) or STRENGTH_RE.search(block_text)
        strength = (
            _canonical_strength(strength_match.group("strength"))
            if strength_match else "Not confidently read"
        )
        form = _canonical_form(block_text)
        generic = anchor.get("generic") or _find_generic(block_text, catalog)
        alias_record = anchor.get("alias_record")
        medicine_name = anchor["candidate_name"]

        direction_lines = []
        for item in block[1:]:
            line = item["text"].strip()
            if _ends_medicine_instruction_section(line):
                break
            if _has_direction(line):
                direction_lines.append(line)
        # Some prescriptions put medicine and instruction on the same line.
        first_line = lines[start]["text"]
        if _has_direction(first_line):
            direction_lines.insert(0, first_line)
        directions_text = " ; ".join(dict.fromkeys(direction_lines)) if direction_lines else "Not confidently read"
        shorthand = interpret_prescription_shorthand(directions_text)

        relevant_confidence = [row.get("confidence") for row in block if row.get("confidence") is not None]
        confidence_values = [_ocr_percent(value) for value in relevant_confidence]
        confidence_values = [value for value in confidence_values if value is not None]
        confidence = min(confidence_values) if confidence_values else None

        form_text = form or "Not specified on prescription"
        key = (_normalise(medicine_name), strength, _normalise(form_text))
        if key in seen:
            continue
        seen.add(key)

        results.append({
            "medicine_text": medicine_name,
            "generic_name": generic,
            "strength_seen": strength,
            "dosage_form_seen": form_text,
            "directions_read_verbatim": directions_text,
            "shorthand_interpretation": shorthand,
            "ocr_confidence_internal": confidence,
            "needs_manual_check": (
                confidence is None or confidence < 90 or not direction_lines
                or shorthand["requires_confirmation"] or not strength_match
                or not form or anchor["identity_kind"] != "known"
            ),
            "catalog_alias_record_id": alias_record.get("id") if alias_record else None,
            "identity_kind": anchor["identity_kind"],
        })

    return results

def match_catalog_record(candidate, catalog=None):
    """Match exact brand/generic identity and strength; form may be filled only
    from one unique matching catalogue record when the prescription omits it.
    """
    catalog = catalog if catalog is not None else load_medicine_catalog()
    strength = _canonical_strength(candidate.get("strength_seen"))
    raw_form = str(candidate.get("dosage_form_seen") or "")
    form_missing = _normalise(raw_form) in {
        _normalise("Not specified on prescription"),
        _normalise("Not confidently read"),
        "",
    }
    form = _normalise(raw_form)
    candidate_generic = _normalise(candidate.get("generic_name"))
    candidate_name = _normalise(candidate.get("medicine_text"))
    alias_record_id = candidate.get("catalog_alias_record_id")

    if not strength or strength == _normalise("Not confidently read"):
        return None

    # An exact source-linked catalogue anchor is stronger than a broad search
    # across an imported registry dump. Still verify the strength and any form
    # that was actually printed.
    if alias_record_id:
        anchored = [item for item in catalog if item.get("id") == alias_record_id]
        if len(anchored) == 1:
            record = anchored[0]
            if _canonical_strength(record.get("strength")) != strength:
                return None
            if not form_missing and _normalise(record.get("dosage_form")) != form:
                return None
            return record

    matches = []
    for record in catalog:
        if _canonical_strength(record.get("strength")) != strength:
            continue

        record_form = _normalise(record.get("dosage_form"))
        if not form_missing and record_form != form:
            continue

        aliases = [record.get("product_name", "")]
        aliases += record.get("brand_names", []) or []
        aliases += record.get("brand_aliases", []) or []
        exact_brand_match = bool(candidate_name and any(
            candidate_name == _normalise(alias) for alias in aliases if alias
        ))
        generic_match = bool(
            candidate_generic
            and candidate_generic == _normalise(record.get("generic_name"))
        )
        exact_record_match = bool(alias_record_id and alias_record_id == record.get("id"))

        if exact_brand_match or generic_match or exact_record_match:
            matches.append(record)

    unique = {item["id"]: item for item in matches}
    if len(unique) == 1:
        return next(iter(unique.values()))

    # A generic-name line can legitimately match both a generic formulation
    # record and a brand-specific record carrying the same active ingredient.
    # Prefer the exact DRAP generic formulation record for generic-name input.
    if candidate_generic and candidate_name == candidate_generic:
        generic_records = [
            item for item in unique.values()
            if item.get("source_type") == "official_drap_smpc"
            and _normalise(item.get("generic_name")) == candidate_generic
        ]
        if len(generic_records) == 1:
            return generic_records[0]

    return None

def analyze_prescription(ocr_items, catalog=None, language="English"):
    """Create patient-readable OCR summaries without generating dose advice."""
    selected_catalog = catalog if catalog is not None else load_medicine_catalog()
    candidates = parse_prescription_ocr(ocr_items, selected_catalog)
    use_field = {
        "English": "approved_uses",
        "Urdu": "approved_uses_ur",
        "Roman Urdu": "approved_uses_roman_urdu",
    }.get(language, "approved_uses")

    results = []
    for candidate in candidates:
        record = match_catalog_record(candidate, selected_catalog)
        if record:
            approved_use = str(record.get(use_field) or record.get("approved_uses") or "").strip()
            if not approved_use:
                approved_use = (
                    "An official product record was found, but an approved-use summary "
                    "from its exact product leaflet is not available in the imported data."
                )
            status = (
                "Generic formulation reference matched"
                if candidate.get("generic_name") and _normalise(candidate.get("medicine_text")) in {
                    _normalise(record.get("generic_name")),
                    _normalise(candidate.get("generic_name")),
                }
                else "Exact product/formulation reference matched"
            )
            source_title = record.get("source_title", "DRAP product information")
            source_url = record.get("smpc_url") or record.get("source_url", "")
            product_name = record.get("product_name") or (record.get("brand_names") or [""])[0]
            composition = record.get("composition") or record.get("generic_name", "Not listed")
            registration = record.get("registration_number", "Not listed")
            manufacturer = record.get("manufacturer") or record.get("marketing_authorization_holder", "Not listed")
            review_status = record.get("review_status", "official_source_unreviewed")
        else:
            approved_use = (
                "No exact product information was matched. The app will not guess what this medicine is used for."
            )
            status = "Needs pharmacist confirmation"
            source_title = "No exact product match"
            source_url = ""
            product_name = "Not verified"
            composition = "Not verified"
            registration = "Not verified"
            manufacturer = "Not verified"
            review_status = "not_matched"

        confidence = candidate.get("ocr_confidence_internal")
        directions = candidate["directions_read_verbatim"]
        if directions == "Not confidently read":
            direction_note = "The written directions could not be read clearly."
        elif candidate["shorthand_interpretation"]["items"]:
            direction_note = "Possible shorthand meanings are shown for understanding only; the prescriber/pharmacist must confirm them."
        else:
            direction_note = "Directions are transcribed as read; confirm the original wording."

        if directions == "Not confidently read":
            direction_safety_note = (
                "OCR transcription only. Directions could not be read clearly; "
                "ask the pharmacist or prescriber to confirm."
            )
        else:
            direction_safety_note = (
                "OCR transcription only. Confirm the exact medicine, dose, route, "
                "timing and duration with the pharmacist or prescriber."
            )

        results.append({
            "Medicine read from prescription": candidate["medicine_text"],
            "Product name": product_name or candidate["medicine_text"],
            "Generic ingredient / composition": composition,
            "Strength read": candidate["strength_seen"],
            "Form read": (
                candidate["dosage_form_seen"]
                if candidate["dosage_form_seen"] != "Not specified on prescription"
                else (
                    "Not written; matching product record lists " + str(record.get("dosage_form", "a dosage form"))
                    if record else "Not specified on prescription"
                )
            ),
            "Directions written on prescription": directions,
            "Possible meaning of short forms": candidate["shorthand_interpretation"]["plain_text"],
            "Short forms need confirmation": candidate["shorthand_interpretation"]["requires_confirmation"],
            "General use from official information": approved_use,
            "Identification status": status,
            "Registration number": registration,
            "Manufacturer / authorization holder": manufacturer,
            "Source title": source_title,
            "Source URL": source_url,
            "Review status": review_status,
            "Needs manual check": candidate["needs_manual_check"] or record is None,
            "OCR confidence internal": confidence,
            "Direction note": direction_note,
            "Direction safety note": direction_safety_note,
        })

    return results
