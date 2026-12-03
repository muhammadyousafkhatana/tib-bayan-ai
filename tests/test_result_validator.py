
import unittest

from modules.result_validator import add_range_comparison


class TestResultValidator(unittest.TestCase):

    def test_result_within_range(self):

        records = [{
            "Test": "Hemoglobin",
            "Result": "13.5",
            "Unit": "g/dL",
            "Reference range": "12.0 - 16.0",
            "OCR confidence": "99.9%"
        }]

        result = add_range_comparison(records)[0]

        self.assertEqual(
            result["Printed-range comparison"],
            "Within printed range"
        )

    def test_result_below_range(self):

        records = [{
            "Test": "Basophils",
            "Result": "01",
            "Unit": "/c.mm",
            "Reference range": "20 - 100",
            "OCR confidence": "87.7%"
        }]

        result = add_range_comparison(records)[0]

        self.assertEqual(
            result["Printed-range comparison"],
            "Below printed range"
        )

        self.assertIn(
            "Low OCR confidence",
            result["Verification"]
        )

    def test_result_above_range(self):

        records = [{
            "Test": "Test A",
            "Result": "120",
            "Unit": "units",
            "Reference range": "10 - 100",
            "OCR confidence": "99.0%"
        }]

        result = add_range_comparison(records)[0]

        self.assertEqual(
            result["Printed-range comparison"],
            "Above printed range"
        )

    def test_missing_reference_range(self):

        records = [{
            "Test": "Test B",
            "Result": "50",
            "Unit": "units",
            "Reference range": "Not detected",
            "OCR confidence": "99.0%"
        }]

        result = add_range_comparison(records)[0]

        self.assertEqual(
            result["Printed-range comparison"],
            "Reference range unavailable"
        )

    def test_qualified_value_needs_review(self):

        records = [{
            "Test": "Test C",
            "Result": "<5",
            "Unit": "units",
            "Reference range": "1 - 10",
            "OCR confidence": "99.0%"
        }]

        result = add_range_comparison(records)[0]

        self.assertEqual(
            result["Printed-range comparison"],
            "Cannot compare - manual review"
        )


if __name__ == "__main__":
    unittest.main()
