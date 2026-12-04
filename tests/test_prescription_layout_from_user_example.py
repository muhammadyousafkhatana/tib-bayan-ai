import unittest

from modules.prescription_analyzer import (
    analyze_prescription,
    load_medicine_catalog,
    parse_prescription_ocr,
)


class TestPrescriptionLayoutFromUserExample(unittest.TestCase):
    def setUp(self):
        self.ocr = [
            {"text": "DIAGNOSIS:", "confidence": 0.99},
            {"text": "1. Augmentin 625mg", "confidence": 0.99},
            {"text": "Acute pharyngitis with fever; Type 2", "confidence": 0.99},
            {"text": "diabetes (controlled)", "confidence": 0.99},
            {"text": "1 Morning 1 Evening - After Meals (30m) - 5 Days", "confidence": 0.98},
            {"text": "VITALS:", "confidence": 0.99},
            {"text": "2. Panadol 500mg", "confidence": 0.99},
            {"text": "2 Tablets Three times a day - After Meals (30m) - 3 Days", "confidence": 0.99},
            {"text": "3. Risek 20mg", "confidence": 0.99},
            {"text": "EXAMINATION:", "confidence": 0.99},
            {"text": "1Capsule Morning - Empty Stomach - 7 Days", "confidence": 0.98},
            {"text": "ADVICE:", "confidence": 0.99},
            {"text": "Gargle with warm salt water three times daily", "confidence": 0.99},
        ]

    def test_finds_exactly_three_medicine_rows(self):
        rows = parse_prescription_ocr(self.ocr)
        self.assertEqual(len(rows), 3)
        self.assertEqual(
            [row["medicine_text"] for row in rows],
            ["Augmentin", "Panadol", "Risek"]
        )

    def test_strengths_are_attached_to_correct_medicine(self):
        rows = parse_prescription_ocr(self.ocr)
        self.assertEqual(
            [row["strength_seen"] for row in rows],
            ["625mg", "500mg", "20mg"]
        )

    def test_directions_are_kept_with_the_correct_medicine(self):
        rows = parse_prescription_ocr(self.ocr)
        self.assertIn("Morning", rows[0]["directions_read_verbatim"])
        self.assertIn("Three times a day", rows[1]["directions_read_verbatim"])
        self.assertIn("Empty Stomach", rows[2]["directions_read_verbatim"])
        self.assertNotIn("Gargle", rows[2]["directions_read_verbatim"])

    def test_exact_catalogue_matches_for_three_sample_brands(self):
        rows = analyze_prescription(self.ocr, language="English")
        self.assertEqual(len(rows), 3)
        self.assertNotEqual(rows[0]["Identification status"], "Needs pharmacist confirmation")
        self.assertNotEqual(rows[1]["Identification status"], "Needs pharmacist confirmation")
        self.assertNotEqual(rows[2]["Identification status"], "Needs pharmacist confirmation")

    def test_panadol_extra_is_not_misidentified_as_plain_panadol(self):
        text = [
            {"text": "1. Panadol Extra 500mg", "confidence": 0.99},
            {"text": "1 Tablet twice a day", "confidence": 0.99},
        ]
        rows = analyze_prescription(text, language="English")
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["Identification status"], "Needs pharmacist confirmation")

    def test_unknown_numbered_medicine_is_retained_as_unmatched(self):
        text = [
            {"text": "1. UnknownBrand 10mg", "confidence": 0.99},
            {"text": "1 Tablet daily for 5 days", "confidence": 0.99},
        ]
        rows = analyze_prescription(text, language="English")
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["Identification status"], "Needs pharmacist confirmation")


if __name__ == "__main__":
    unittest.main()
