import unittest
from pathlib import Path


class TestFollowupUIContract(unittest.TestCase):
    def test_optional_followup_is_present_in_single_page_app(self):
        app = Path(__file__).resolve().parents[1] / "app.py"
        source = app.read_text(encoding="utf-8")
        self.assertIn("Have another question? (Optional)", source)
        self.assertIn("st.chat_input(", source)
        self.assertIn("generate_followup_answer", source)
        self.assertIn("analysis[\"language\"]", source)

    def test_uploaded_file_change_clears_followup_history(self):
        app = Path(__file__).resolve().parents[1] / "app.py"
        source = app.read_text(encoding="utf-8")
        reset_section = source[source.index("def reset_analysis():"):source.index("def extract_uploaded_document")]
        self.assertIn('pop("tib_chat_history", None)', reset_section)


if __name__ == "__main__":
    unittest.main()
