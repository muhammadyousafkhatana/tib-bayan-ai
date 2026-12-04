import unittest
from pathlib import Path


class TestPrescriptionUIContract(unittest.TestCase):

    def test_only_one_warning_in_main_app(self):
        root = Path(__file__).resolve().parents[1]
        app_text = (root / "app.py").read_text(encoding="utf-8")
        self.assertEqual(app_text.count("st.warning("), 1)

    def test_prescription_summary_table_is_present(self):
        root = Path(__file__).resolve().parents[1]
        app_text = (root / "app.py").read_text(encoding="utf-8")
        self.assertIn("Your prescription, explained simply", app_text)
        self.assertIn("Possible meaning of short forms", app_text)
        self.assertIn("st.dataframe(", app_text)


if __name__ == "__main__":
    unittest.main()
