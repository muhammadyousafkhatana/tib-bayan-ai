import unittest

from modules.prescription_analyzer import parse_prescription_ocr


class TestPrescriptionParserDedup(unittest.TestCase):
    def setUp(self):
        self.catalog = [
            {
                "id": "amox-500-cap",
                "generic_name": "amoxicillin",
                "brand_names": [],
                "strength": "500mg",
                "dosage_form": "hard capsule",
                "approved_uses": "General reference only",
                "source_title": "Test leaflet",
                "source_url": "https://example.org/amox",
                "source_organization": "Test",
                "review_status": "official_source_unreviewed",
            },
            {
                "id": "para-500-tab",
                "generic_name": "paracetamol",
                "brand_names": [],
                "strength": "500mg",
                "dosage_form": "tablet",
                "approved_uses": "General reference only",
                "source_title": "Test leaflet",
                "source_url": "https://example.org/para",
                "source_organization": "Test",
                "review_status": "official_source_unreviewed",
            },
            {
                "id": "omep-20-cap",
                "generic_name": "omeprazole",
                "brand_names": [],
                "strength": "20mg",
                "dosage_form": "hard capsule",
                "approved_uses": "General reference only",
                "source_title": "Test leaflet",
                "source_url": "https://example.org/omep",
                "source_organization": "Test",
                "review_status": "official_source_unreviewed",
            },
        ]

    def test_three_medicine_prescription_returns_three_rows(self):
        ocr = [
            {"text": "Prescription", "confidence": 0.99},
            {"text": "1. Tab Amoxicillin", "confidence": 0.99},
            {"text": "500 mg capsule", "confidence": 0.99},
            {"text": "1-0-1 for 5 days", "confidence": 0.98},
            {"text": "2. Tab Paracetamol", "confidence": 0.99},
            {"text": "500 mg tablet", "confidence": 0.99},
            {"text": "BID after food", "confidence": 0.98},
            {"text": "3. Cap Omeprazole", "confidence": 0.99},
            {"text": "20 mg capsule", "confidence": 0.99},
            {"text": "OD", "confidence": 0.96},
        ]
        rows = parse_prescription_ocr(ocr, catalog=self.catalog)
        self.assertEqual(len(rows), 3)
        self.assertEqual(
            [row["medicine_text"].lower() for row in rows],
            ["amoxicillin", "paracetamol", "omeprazole"],
        )

    def test_same_medicine_repeated_in_ocr_is_not_duplicated(self):
        ocr = [
            {"text": "Amoxicillin 500 mg capsule", "confidence": 0.99},
            {"text": "1-0-1 for 5 days", "confidence": 0.98},
            {"text": "Amoxicillin 500 mg capsule", "confidence": 0.97},
            {"text": "1-0-1 for 5 days", "confidence": 0.98},
        ]
        rows = parse_prescription_ocr(ocr, catalog=self.catalog)
        self.assertEqual(len(rows), 1)

    def test_unknown_brand_split_across_lines_is_one_candidate(self):
        ocr = [
            {"text": "Zylofar", "confidence": 0.97},
            {"text": "250 mg", "confidence": 0.98},
            {"text": "tablet", "confidence": 0.98},
            {"text": "1-0-1", "confidence": 0.96},
        ]
        rows = parse_prescription_ocr(ocr, catalog=self.catalog)
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["medicine_text"], "Zylofar")

    def test_heading_and_direction_lines_do_not_become_medicines(self):
        ocr = [
            {"text": "Prescription", "confidence": 0.99},
            {"text": "Morning and evening", "confidence": 0.99},
            {"text": "1-0-1 after food", "confidence": 0.99},
            {"text": "For 5 days", "confidence": 0.99},
        ]
        rows = parse_prescription_ocr(ocr, catalog=self.catalog)
        self.assertEqual(rows, [])


if __name__ == "__main__":
    unittest.main()
