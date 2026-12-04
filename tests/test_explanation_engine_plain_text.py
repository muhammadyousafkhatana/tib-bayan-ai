import json
import unittest
from types import SimpleNamespace

from modules.explanation_engine import generate_explanation


class TestPlainTextGroqSummary(unittest.TestCase):
    def setUp(self):
        self.reference = [{
            "title": "Hemoglobin",
            "topic": "Hemoglobin",
            "content": "Hemoglobin is a protein in red blood cells that carries oxygen.",
            "source_title": "Complete Blood Count: MedlinePlus",
            "source_url": "https://medlineplus.gov/lab-tests/complete-blood-count-cbc/",
            "review_status": "requires_clinical_review",
        }]
        self.report = [{
            "Test": "Hemoglobin",
            "Result": "12.6",
            "Unit": "g/dL",
            "Reference range": "12.5 - 16",
            "Printed-range comparison": "Within printed range",
            "OCR confidence": "99.9%",
        }]
        self.calls = []
        message = SimpleNamespace(content=(
            "Your uploaded report shows a hemoglobin result of 12.6 g/dL, "
            "within the laboratory range printed on the report. Hemoglobin "
            "is a protein in red blood cells that carries oxygen. This is an "
            "educational explanation, not a diagnosis. Discuss personal "
            "medical decisions with a qualified healthcare professional."
        ))
        response = SimpleNamespace(choices=[SimpleNamespace(message=message)])

        def fake_create(**kwargs):
            self.calls.append(kwargs)
            return response

        self.client = SimpleNamespace(chat=SimpleNamespace(
            completions=SimpleNamespace(create=fake_create)
        ))

    def test_returns_one_plain_short_paragraph(self):
        result = generate_explanation(
            question="Summarize this uploaded report only.",
            retrieved_passages=self.reference,
            language="English",
            report_results=self.report,
            client=self.client,
        )
        self.assertTrue(result["summary"])
        self.assertNotIn("\n", result["summary"])
        self.assertLessEqual(len(result["summary"].split()), 95)
        self.assertNotIn("response_format", self.calls[0])
        self.assertEqual(self.calls[0]["reasoning_effort"], "low")

    def test_payload_contains_only_selected_report_fields(self):
        report = [dict(self.report[0], patient_name="Private Person", Original="full OCR line")]
        generate_explanation(
            question="Summarize this uploaded report only.",
            retrieved_passages=self.reference,
            language="English",
            report_results=report,
            client=self.client,
        )
        payload = json.loads(self.calls[-1]["messages"][1]["content"])
        serialized = json.dumps(payload)
        self.assertNotIn("Private Person", serialized)
        self.assertNotIn("full OCR line", serialized)
        self.assertIn("Hemoglobin", serialized)


if __name__ == "__main__":
    unittest.main()
