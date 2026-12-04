import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
APP = (ROOT / "app.py").read_text(encoding="utf-8")


class TestPrescriptionPatientFriendlyTable(unittest.TestCase):
    def test_table_uses_only_four_plain_language_columns(self):
        expected = [
            '"Medicine"',
            '"What it is generally used for"',
            '"Directions written by doctor"',
            '"Short forms in simple words"',
        ]
        for column in expected:
            self.assertIn(column, APP)

        start = APP.index("        display_rows = []", APP.index("def render_prescription_results"))
        end = APP.index("        st.markdown(", start)
        display_block = APP[start:end]
        self.assertEqual(display_block.count('display_rows.append({'), 1)
        self.assertNotIn('"OCR confidence"', display_block)
        self.assertNotIn('"Registration number"', display_block)
        self.assertNotIn('"Manufacturer / authorization holder"', display_block)
        self.assertNotIn('"Review status"', display_block)
        self.assertNotIn('"Match status"', display_block)


if __name__ == "__main__":
    unittest.main()
