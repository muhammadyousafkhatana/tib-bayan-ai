import json
import unittest
from types import SimpleNamespace

from modules.explanation_engine import generate_followup_answer


class FakeClient:
    def __init__(self, content="Hemoglobin is a protein in red blood cells that carries oxygen."):
        self.content = content
        self.last_request = None
        self.chat = SimpleNamespace(completions=SimpleNamespace(create=self.create))

    def create(self, **kwargs):
        self.last_request = kwargs
        message = SimpleNamespace(content=self.content)
        return SimpleNamespace(choices=[SimpleNamespace(message=message)])


class TestReportFollowup(unittest.TestCase):
    def setUp(self):
        self.client = FakeClient()
        self.rows = [{
            "Test": "Hemoglobin",
            "Result": "12.6",
            "Unit": "g/dL",
            "Reference range": "12.5-16",
            "Printed-range comparison": "Within printed range",
            "OCR confidence": "99.9%",
            "patient_name": "Test Patient",
            "Original OCR line": "Test Patient Hemoglobin 12.6",
        }]
        self.refs = [{
            "title": "Hemoglobin",
            "topic": "CBC",
            "content": "Hemoglobin is a protein in red blood cells that carries oxygen.",
            "source_title": "Educational source",
            "source_url": "https://www.dra.gov.pk/summary-of-product-characteristics-smpc/",
            "category": "educational",
            "jurisdiction": "Pakistan",
        }]

    def test_answer_returns_one_concise_paragraph(self):
        answer = generate_followup_answer(
            "What does hemoglobin mean?", self.refs, "English",
            self.rows, client=self.client,
        )
        self.assertEqual(answer, self.client.content)
        self.assertLessEqual(len(answer.split()), 110)
        self.assertNotIn("\n", answer)

    def test_only_uploaded_report_fields_are_sent(self):
        generate_followup_answer(
            "Explain my result", self.refs, "English",
            self.rows, client=self.client,
        )
        payload = json.loads(self.client.last_request["messages"][1]["content"])
        row = payload["uploaded_report_results_only"][0]
        self.assertEqual(row["test_name"], "Hemoglobin")
        self.assertNotIn("patient_name", json.dumps(payload))
        self.assertNotIn("Test Patient", json.dumps(payload))
        self.assertNotIn("Original OCR line", json.dumps(payload))
        self.assertNotIn("OCR confidence", json.dumps(payload))

    def test_history_is_limited_to_six_messages(self):
        history = [
            {"role": "user", "content": f"question {i}"}
            for i in range(10)
        ]
        generate_followup_answer(
            "Explain the range", self.refs, "English", self.rows,
            conversation_history=history, client=self.client,
        )
        payload = json.loads(self.client.last_request["messages"][1]["content"])
        self.assertEqual(len(payload["recent_conversation_about_this_same_report"]), 6)

    def test_empty_followup_is_rejected(self):
        with self.assertRaises(ValueError):
            generate_followup_answer(
                "", self.refs, "English", self.rows, client=self.client
            )


if __name__ == "__main__":
    unittest.main()
