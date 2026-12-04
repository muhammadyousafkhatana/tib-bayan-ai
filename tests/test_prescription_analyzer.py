import unittest

from modules.prescription_analyzer import (
    analyze_prescription,
    load_medicine_catalog,
    match_catalog_record,
    parse_prescription_ocr,
)


class TestPrescriptionAnalyzer(unittest.TestCase):
    def test_matches_amoxicillin_only_when_ingredient_strength_and_form_match(self):
        rows = analyze_prescription([
            {"text": "Amoxicillin 500 mg capsule", "confidence": 0.99},
            {"text": "1-0-1 for 5 days", "confidence": 0.96},
        ])
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["Identification status"], "Generic formulation reference matched")
        self.assertIn("certain bacterial infections", rows[0]["General use from official information"])
        self.assertIn("OCR transcription only", rows[0]["Direction safety note"])

    def test_paracetamol_suspension_matches_exact_strength_and_form(self):
        rows = analyze_prescription([
            {"text": "Paracetamol 160mg/5ml syrup", "confidence": 0.99},
            {"text": "5ml BD", "confidence": 0.96},
        ])
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["Identification status"], "Generic formulation reference matched")

    def test_wrong_dosage_form_does_not_match(self):
        candidate = {
            "generic_name": "amoxicillin",
            "strength_seen": "500mg",
            "dosage_form_seen": "tablet",
        }
        self.assertIsNone(match_catalog_record(candidate, load_medicine_catalog()))

    def test_unknown_brand_is_not_guessed(self):
        rows = analyze_prescription([
            {"text": "Zylofar 250 mg tablet", "confidence": 0.99},
            {"text": "1-0-1", "confidence": 0.98},
        ])
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["Identification status"], "Needs pharmacist confirmation")
        self.assertEqual(rows[0]["Source URL"], "")

    def test_prescribed_directions_are_transcribed_not_reinterpreted(self):
        candidates = parse_prescription_ocr([
            {"text": "Amoxicillin 500 mg capsule", "confidence": 0.99},
            {"text": "1-0-1 after food x 5 days", "confidence": 0.99},
        ])
        self.assertIn("1-0-1 after food x 5 days", candidates[0]["directions_read_verbatim"])

    def test_supports_additional_drap_generic_formulations(self):
        cases = [
            ([{"text": "Azithromycin 250 mg tablet", "confidence": 0.99}], "azithromycin"),
            ([{"text": "Ibuprofen 400 mg tablet", "confidence": 0.99}], "ibuprofen"),
            ([{"text": "Omeprazole 20 mg capsule", "confidence": 0.99}], "omeprazole"),
        ]
        for ocr_items, expected_generic in cases:
            rows = analyze_prescription(ocr_items)
            self.assertEqual(len(rows), 1)
            self.assertEqual(rows[0]["Identification status"], "Generic formulation reference matched")
            self.assertIn(expected_generic.capitalize(), rows[0]["Medicine read from prescription"])

    def test_general_use_is_localized(self):
        rows = analyze_prescription(
            [{"text": "Paracetamol 500 mg tablet", "confidence": 0.99}],
            language="Urdu",
        )
        self.assertEqual(len(rows), 1)
        self.assertIn("پیراسیٹامول", rows[0]["General use from official information"])

    def test_roman_urdu_general_use_is_localized(self):
        rows = analyze_prescription(
            [{"text": "Omeprazole 20 mg capsule", "confidence": 0.99}],
            language="Roman Urdu",
        )
        self.assertEqual(len(rows), 1)
        self.assertIn("Omeprazole", rows[0]["General use from official information"])

    def test_catalog_records_require_review_and_sources(self):
        catalog = load_medicine_catalog()
        self.assertGreaterEqual(len(catalog), 4)
        allowed_review_states = {
            "official_source_unreviewed",
            "manufacturer_source_unreviewed",
        }
        for item in catalog:
            self.assertIn(item["review_status"], allowed_review_states)
            self.assertTrue(item["source_url"].startswith("https://"))
            self.assertFalse(item["brand_or_registration_confirmed"])
            self.assertTrue(item.get("clinical_review_required", True))


if __name__ == "__main__":
    unittest.main()
