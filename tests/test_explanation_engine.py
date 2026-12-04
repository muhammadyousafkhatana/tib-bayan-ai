import json
import unittest
from types import SimpleNamespace

from modules.explanation_engine import generate_explanation


class TestExplanationEngine(unittest.TestCase):
    def setUp(self):
        self.references = [{
            "title": "Hemoglobin",
            "topic": "Hemoglobin",
            "content": "Hemoglobin is a protein in red blood cells that carries oxygen.",
            "source_title": "Complete Blood Count (CBC): MedlinePlus",
            "source_url": "https://medlineplus.gov/lab-tests/complete-blood-count-cbc/",
            "review_status": "requires_clinical_review",
        }]
        self.report_results = [{
            "Test": "Hemoglobin",
            "Result": "12.6",
            "Unit": "gm/dL",
            "Reference range": "12.5 - 16",
            "Printed-range comparison": "Within printed range",
            "OCR confidence": "99.9%",
        }]
        self.calls = []
        response_message = SimpleNamespace(content=json.dumps({
            "summary": (
                "Your uploaded CBC report shows a hemoglobin result of 12.6 gm/dL, "
                "within the range printed by the laboratory. Hemoglobin is a "
                "protein in red blood cells that carries oxygen. Please compare "
                "the extracted value with the original report. This explanation "
                "is educational and is not a diagnosis."
            )
        }))
        response = SimpleNamespace(
            choices=[SimpleNamespace(message=response_message)]
        )

        def fake_create(**kwargs):
            self.calls.append(kwargs)
            return response

        self.fake_client = SimpleNamespace(
            chat=SimpleNamespace(
                completions=SimpleNamespace(create=fake_create)
            )
        )

    def test_generates_one_report_summary(self):
        answer = generate_explanation(
            question="Summarize only this uploaded CBC report.",
            retrieved_passages=self.references,
            language="English",
            report_results=self.report_results,
            client=self.fake_client,
        )
        self.assertTrue(answer["summary"])
        self.assertEqual(answer["summary"], answer["simple_explanation"])
        self.assertNotIn("\n", answer["summary"])
        self.assertLessEqual(len(answer["summary"].split()), 95)

    def test_only_uploaded_report_fields_are_sent(self):
        report_with_private_field = [
            dict(self.report_results[0], patient_name="Private Person")
        ]
        generate_explanation(
            question="Summarize only this uploaded CBC report.",
            retrieved_passages=self.references,
            language="English",
            report_results=report_with_private_field,
            client=self.fake_client,
        )
        payload = json.loads(self.calls[-1]["messages"][1]["content"])
        self.assertNotIn("Private Person", json.dumps(payload))
        self.assertNotIn("patient_name", json.dumps(payload))
        self.assertEqual(
            payload["uploaded_report_results_only"][0]["test_name"],
            "Hemoglobin",
        )

    def test_empty_report_is_rejected(self):
        with self.assertRaises(ValueError):
            generate_explanation(
                question="Summarize this report.",
                retrieved_passages=self.references,
                language="English",
                report_results=[],
                client=self.fake_client,
            )


if __name__ == "__main__":
    unittest.main()
