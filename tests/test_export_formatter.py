import csv
import io
import json
import unittest

from modules.export_formatter import (
    make_csv,
    make_json,
    to_user_friendly_records,
)


class TestPatientFriendlyExports(unittest.TestCase):
    def setUp(self):
        self.records = [
            {
                "Test": "Hemoglobin",
                "Result": "12.6",
                "Unit": "gm/dL",
                "Reference range": "12.5 - 16",
                "Printed-range comparison": "Within printed range",
                "OCR confidence": "99.9%",
                "Review": "Verify original",
                "Verification": "Verify against original report",
                "Original OCR line": "Haemoglobin 12.6",
            },
            {
                "Test": "Basophils",
                "Result": "01",
                "Unit": "/c.mm",
                "Reference range": "20 - 100",
                "Printed-range comparison": "Below printed range",
                "OCR confidence": "87.7%",
                "Review": "Check OCR",
                "Verification": "Low OCR confidence - verify original",
            },
        ]

    def test_export_contains_only_plain_language_fields(self):
        rows = to_user_friendly_records(self.records)
        self.assertEqual(
            list(rows[0].keys()),
            ["Test name", "Your result", "Lab's reference range", "What this means"],
        )
        self.assertNotIn("OCR confidence", rows[0])
        self.assertNotIn("Original OCR line", rows[0])

    def test_units_are_added_to_result_and_range(self):
        row = to_user_friendly_records(self.records)[0]
        self.assertEqual(row["Your result"], "12.6 gm/dL")
        self.assertEqual(row["Lab's reference range"], "12.5 - 16 gm/dL")

    def test_low_confidence_value_is_not_presented_as_a_reliable_comparison(self):
        row = to_user_friendly_records(self.records)[1]
        self.assertEqual(
            row["What this means"],
            "Please check the original report",
        )

    def test_csv_has_only_four_simple_columns(self):
        content = make_csv(self.records)
        parsed = list(csv.DictReader(io.StringIO(content.lstrip("\ufeff"))))
        self.assertEqual(
            list(parsed[0].keys()),
            ["Test name", "Your result", "Lab's reference range", "What this means"],
        )
        self.assertNotIn("OCR confidence", content)
        self.assertNotIn("Original OCR line", content)

    def test_json_has_readable_report_summary_and_results(self):
        content = make_json(self.records, "This is a short report summary.")
        payload = json.loads(content)
        self.assertEqual(payload["report_type"], "CBC")
        self.assertEqual(payload["report_summary"], "This is a short report summary.")
        self.assertEqual(len(payload["results"]), 2)
        self.assertNotIn("OCR confidence", content)
        self.assertNotIn("Original OCR line", content)


if __name__ == "__main__":
    unittest.main()
