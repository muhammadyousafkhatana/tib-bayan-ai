
import unittest

from modules.privacy import sanitize_external_text


class TestPrivacy(unittest.TestCase):

    def test_redacts_mobile_number(self):
        text = "Contact patient at 03001234567"
        result = sanitize_external_text(text)
        self.assertNotIn("03001234567", result)

    def test_redacts_cnic(self):
        text = "CNIC 12345-1234567-1"
        result = sanitize_external_text(text)
        self.assertNotIn("12345-1234567-1", result)

    def test_redacts_email(self):
        text = "Email patient@example.com"
        result = sanitize_external_text(text)
        self.assertNotIn("patient@example.com", result)

    def test_redacts_labelled_patient_name(self):
        text = "Patient Name: Ahmad Khan, explain my CBC"
        result = sanitize_external_text(text)
        self.assertNotIn("Ahmad Khan", result)

    def test_preserves_medical_question(self):
        text = "What does hemoglobin measure?"
        result = sanitize_external_text(text)
        self.assertEqual(text, result)


if __name__ == "__main__":
    unittest.main()
