import unittest

from modules.prescription_analyzer import (
    analyze_prescription,
    interpret_prescription_shorthand,
    load_medicine_catalog,
    match_catalog_record,
    parse_prescription_ocr,
)


class TestExpandedPrescriptionAnalyzer(unittest.TestCase):
    def test_common_short_forms_are_explained_as_possible_meanings(self):
        result = interpret_prescription_shorthand("1 tab BID after food")
        self.assertIn("Twice a day", result["plain_text"])
        self.assertFalse(result["requires_confirmation"])

    def test_od_is_ambiguous_and_flagged(self):
        result = interpret_prescription_shorthand("OD")
        self.assertTrue(result["requires_confirmation"])
        self.assertIn("Ambiguous", result["plain_text"])

    def test_bd_is_flagged_for_confirmation(self):
        result = interpret_prescription_shorthand("BD")
        self.assertTrue(result["requires_confirmation"])

    def test_prn_is_not_given_a_specific_dose(self):
        result = interpret_prescription_shorthand("PRN")
        self.assertTrue(result["requires_confirmation"])
        self.assertIn("maximum", result["plain_text"])

    def test_schedule_pattern_is_not_converted_to_a_dose(self):
        result = interpret_prescription_shorthand("1-0-1")
        self.assertTrue(result["requires_confirmation"])
        self.assertIn("cannot be safely inferred", result["plain_text"])

    def test_prescription_row_has_patient_friendly_summary_fields(self):
        rows = analyze_prescription([
            {"text": "Amoxicillin 500 mg capsule", "confidence": 0.99},
            {"text": "1-0-1 after food x 5 days", "confidence": 0.98},
        ], language="English")
        self.assertEqual(len(rows), 1)
        row = rows[0]
        self.assertIn("Possible meaning of short forms", row)
        self.assertIn("General use from official information", row)
        self.assertTrue(row["Needs manual check"])

    def test_brand_match_requires_exact_formulation(self):
        catalog = [{
            "id": "test-brand-001",
            "product_name": "Sample Brand",
            "brand_names": ["Sample Brand"],
            "generic_name": "sample ingredient",
            "strength": "250mg",
            "dosage_form": "tablet",
            "approved_uses": "",
            "source_title": "DRAP SmPC",
            "source_url": "https://www.dra.gov.pk/example.pdf",
            "source_organization": "DRAP",
            "review_status": "official_source_unreviewed",
        }]
        candidate = {
            "medicine_text": "Sample Brand",
            "generic_name": None,
            "strength_seen": "250mg",
            "dosage_form_seen": "tablet",
        }
        self.assertEqual(match_catalog_record(candidate, catalog)["id"], "test-brand-001")
        candidate["dosage_form_seen"] = "hard capsule"
        self.assertIsNone(match_catalog_record(candidate, catalog))

    def test_prescription_is_not_matched_when_strength_is_missing(self):
        candidate = {
            "medicine_text": "Amoxicillin",
            "generic_name": "amoxicillin",
            "strength_seen": "Not confidently read",
            "dosage_form_seen": "hard capsule",
        }
        self.assertIsNone(match_catalog_record(candidate, load_medicine_catalog()))


if __name__ == "__main__":
    unittest.main()
