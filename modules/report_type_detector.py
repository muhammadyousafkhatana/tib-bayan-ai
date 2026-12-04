"""Conservative hints for common lab report types not supported by the CBC MVP."""

import re


REPORT_SIGNATURES = {
    "Liver Function Test (LFT)": {
        "phrases": ["liver function test", "liver function tests", "lft profile"],
        "terms": ["alt", "ast", "sgpt", "sgot", "bilirubin", "alkaline phosphatase", "alp", "ggt"],
    },
    "Renal/Kidney Function Test (RFT/KFT)": {
        "phrases": ["renal function test", "renal function tests", "kidney function test", "kidney function tests"],
        "terms": ["creatinine", "blood urea", "urea", "bun", "egfr", "uric acid"],
    },
    "Lipid Profile": {
        "phrases": ["lipid profile", "lipid panel"],
        "terms": ["total cholesterol", "triglycerides", "hdl cholesterol", "ldl cholesterol"],
    },
    "Thyroid Function Test": {
        "phrases": ["thyroid function test", "thyroid profile"],
        "terms": ["tsh", "free t3", "free t4", "thyroxine", "triiodothyronine"],
    },
    "Blood Glucose / HbA1c Test": {
        "phrases": ["hba1c", "glycated hemoglobin", "fasting blood sugar", "fasting glucose"],
        "terms": ["blood glucose", "random blood sugar", "rbs", "fbs", "estimated average glucose"],
    },
    "Urine Examination": {
        "phrases": ["urine complete examination", "urine routine examination", "urine analysis", "urine dr"],
        "terms": ["urine protein", "urine glucose", "pus cells", "urine microscopy", "specific gravity"],
    },
}


def detect_other_report_type(ocr_items):
    """Return a likely non-CBC report label, using conservative keyword evidence."""
    text = " ".join(
        str(item.get("text", "") if isinstance(item, dict) else item)
        for item in (ocr_items or [])
    ).lower()
    normalized = re.sub(r"\s+", " ", text)

    candidates = []
    for label, signature in REPORT_SIGNATURES.items():
        phrase_hits = sum(1 for phrase in signature["phrases"] if phrase in normalized)
        term_hits = sum(
            1 for term in signature["terms"]
            if re.search(r"(?<![a-z0-9])" + re.escape(term) + r"(?![a-z0-9])", normalized)
        )
        # A specific report title is enough; otherwise require multiple analytes.
        if phrase_hits >= 1 or term_hits >= 2:
            candidates.append((phrase_hits * 3 + term_hits, label))

    if not candidates:
        return None
    candidates.sort(reverse=True)
    return candidates[0][1]
