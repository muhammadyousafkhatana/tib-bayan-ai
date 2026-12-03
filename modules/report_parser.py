
import re


# Common CBC test names and their alternative labels
CBC_TESTS = {
    "Hemoglobin": [
        "haemoglobin",
        "hemoglobin",
        "hb",
        "hgb"
    ],
    "RBC Count": [
        "erythrocyte rbc count",
        "red blood cell count",
        "rbc count",
        "rbc"
    ],
    "PCV": [
        "pcv packed cell volume",
        "packed cell volume",
        "hematocrit",
        "haematocrit",
        "pcv",
        "hct"
    ],
    "MCV": [
        "mean corpuscular volume",
        "mcv"
    ],
    "MCH": [
        "mean corpuscular haemoglobin",
        "mean corpuscular hemoglobin",
        "mch"
    ],
    "MCHC": [
        "mean corpuscular haemoglobin concentration",
        "mean corpuscular hemoglobin concentration",
        "mchc"
    ],
    "RDW": [
        "red cell distribution width",
        "rdw"
    ],
    "Total Leucocyte Count": [
        "total leucocytes wbc count",
        "total leucocyte count",
        "total leukocyte count",
        "white blood cell count",
        "wbc",
        "tlc"
    ],
    "Absolute Neutrophil Count": [
        "absolute neutrophils count",
        "absolute neutrophil count"
    ],
    "Absolute Lymphocyte Count": [
        "absolute lymphocyte count",
        "absolute lymphocytes count"
    ],
    "Absolute Monocyte Count": [
        "absolute monocyte count",
        "absolute monocytes count"
    ],
    "Absolute Eosinophil Count": [
        "absolute eosinophil count",
        "absolute eosinophils count"
    ],
    "Absolute Basophil Count": [
        "absolute basophil count",
        "absolute basophils count"
    ],
    "Neutrophils": [
        "neutrophils",
        "neutrophil"
    ],
    "Lymphocytes": [
        "lymphocytes",
        "lymphocyte"
    ],
    "Monocytes": [
        "monocytes",
        "monocyte"
    ],
    "Eosinophils": [
        "eosinophils",
        "eosinophil"
    ],
    "Basophils": [
        "basophils",
        "basophil"
    ],
    "Platelet Count": [
        "platelet count",
        "platelets",
        "plt"
    ],
    "MPV": [
        "mean platelet volume",
        "mpv"
    ],
    "PCT": [
        "platelet haematocrit",
        "platelet hematocrit",
        "pct"
    ],
    "PDW": [
        "platelet distribution width",
        "pdw"
    ]
}


def normalize_text(text):
    """Normalize labels for matching."""
    return re.sub(
        r"[^a-z0-9%]+",
        " ",
        text.lower()
    ).strip()


# Match longer labels before shorter aliases.
ALIASES = sorted(
    [
        (normalize_text(alias), test_name)
        for test_name, aliases in CBC_TESTS.items()
        for alias in aliases
    ],
    key=lambda item: len(item[0]),
    reverse=True
)


NUMBER_RE = re.compile(
    r"^\s*(?P<value>[<>≤≥]?\s*-?\d[\d,]*(?:\.\d+)?)"
)

RANGE_RE = re.compile(
    r"^\s*(?P<low>-?\d[\d,]*(?:\.\d+)?)"
    r"\s*(?:-|–|—|to)\s*"
    r"(?P<high>-?\d[\d,]*(?:\.\d+)?)\s*$",
    re.IGNORECASE
)


def identify_test(line):
    """Identify a CBC test name from an OCR line."""

    normalized = normalize_text(line)

    for alias, test_name in ALIASES:

        if (
            normalized == alias
            or normalized.startswith(alias + " ")
        ):
            return test_name

    return None


def format_confidence(score):
    if score is None:
        return "Unavailable"

    try:
        score = float(score)

        if score <= 1:
            score *= 100

        return f"{score:.1f}%"

    except (ValueError, TypeError):
        return "Unavailable"


def parse_cbc_results(ocr_items):
    """
    Parse CBC results where the OCR output separates
    test names, values, units and reference ranges
    into individual text lines.
    """

    # Normalize OCR input into dictionaries.
    lines = []

    for item in ocr_items:

        if isinstance(item, dict):
            lines.append({
                "text": str(item.get("text", "")).strip(),
                "confidence": item.get("confidence")
            })
        else:
            lines.append({
                "text": str(item).strip(),
                "confidence": None
            })

    # Locate every recognized test label.
    labels = []

    for index, item in enumerate(lines):

        test_name = identify_test(item["text"])

        if test_name:
            labels.append((index, test_name))

    results = []

    for label_position, (start, test_name) in enumerate(labels):

        # Each test's data ends before the next test label.
        if label_position + 1 < len(labels):
            end = labels[label_position + 1][0]
        else:
            end = len(lines)

        block = lines[start:end]

        value = None
        unit = "Not detected"
        reference_range = "Not detected"
        confidence = None
        value_index = None

        # Find the first numerical result after its label.
        for index in range(1, len(block)):

            line = block[index]["text"]

            # A reference range is not the result.
            if RANGE_RE.fullmatch(line):
                continue

            match = NUMBER_RE.match(line)

            if match:
                value = match.group("value").replace(" ", "")
                confidence = block[index]["confidence"]
                value_index = index

                # Also support a unit on the same line.
                unit = line[match.end():].strip() or "Not detected"
                break

        if value is None:
            continue

        # Find the unit and reference range.
        for index in range(value_index + 1, len(block)):

            line = block[index]["text"]

            range_match = RANGE_RE.fullmatch(line)

            if range_match:

                reference_range = (
                    f"{range_match.group('low')} - "
                    f"{range_match.group('high')}"
                )

            elif unit == "Not detected" and line:

                unit = line

        confidence_text = format_confidence(confidence)

        try:
            score = float(confidence)

            if score <= 1:
                score *= 100

            review = (
                "Check OCR"
                if score < 90
                else "Verify original"
            )

        except (ValueError, TypeError):
            review = "Check manually"

        results.append({
            "Test": test_name,
            "Result": value,
            "Unit": unit,
            "Reference range": reference_range,
            "OCR confidence": confidence_text,
            "Review": review
        })

    return results
