import unittest

from modules.report_type_detector import detect_other_report_type


class TestOtherReportDetection(unittest.TestCase):
    def test_detects_lft(self):
        items = [{"text": "Liver Function Test"}, {"text": "ALT AST Bilirubin"}]
        self.assertEqual(detect_other_report_type(items), "Liver Function Test (LFT)")

    def test_detects_lipid_profile(self):
        items = [{"text": "Lipid Profile"}, {"text": "Total Cholesterol"}, {"text": "Triglycerides"}]
        self.assertEqual(detect_other_report_type(items), "Lipid Profile")

    def test_unknown_text_returns_none(self):
        self.assertIsNone(detect_other_report_type([{"text": "Medical Report"}]))


if __name__ == "__main__":
    unittest.main()
