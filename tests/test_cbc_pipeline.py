
import unittest

from modules.report_parser import parse_cbc_results
from modules.result_validator import add_range_comparison


class TestCBCPipeline(unittest.TestCase):

    def test_ocr_to_structured_validation(self):

        simulated_ocr = [
            {"text": "Haemoglobin (Hb)", "confidence": 0.99},
            {"text": "12.6", "confidence": 0.99},
            {"text": "gm/dL", "confidence": 0.99},
            {"text": "12.5-16", "confidence": 0.99},

            {"text": "Platelet count", "confidence": 0.99},
            {"text": "221", "confidence": 0.99},
            {"text": "10^3/μl", "confidence": 0.99},
            {"text": "150-450", "confidence": 0.99}
        ]

        parsed = parse_cbc_results(simulated_ocr)
        validated = add_range_comparison(parsed)

        self.assertEqual(len(validated), 2)

        self.assertEqual(
            validated[0]["Printed-range comparison"],
            "Within printed range"
        )

        self.assertEqual(
            validated[1]["Printed-range comparison"],
            "Within printed range"
        )


if __name__ == "__main__":
    unittest.main()
