
import json
import unittest

from types import SimpleNamespace

from modules.explanation_engine import generate_explanation


class TestExplanationEngine(unittest.TestCase):

    def setUp(self):

        self.reference = [{
            "title": "Hemoglobin",
            "topic": "Hemoglobin",
            "content": "Hemoglobin carries oxygen in red blood cells.",
            "source_title": "CBC: MedlinePlus",
            "source_url": "https://medlineplus.gov/lab-tests/complete-blood-count-cbc/",
            "review_status": "requires_clinical_review"
        }]

        self.expected_answer = {
            "simple_explanation": "Hemoglobin is a protein that carries oxygen.",
            "report_context": "The provided information is educational.",
            "next_step": "Discuss personal medical questions with a doctor.",
            "cautions": ["This is not a diagnosis."]
        }

        self.calls = []

        message = SimpleNamespace(
            content=json.dumps(self.expected_answer)
        )

        response = SimpleNamespace(
            choices=[SimpleNamespace(message=message)]
        )

        def fake_create(**kwargs):
            self.calls.append(kwargs)
            return response

        self.fake_client = SimpleNamespace(
            chat=SimpleNamespace(
                completions=SimpleNamespace(create=fake_create)
            )
        )

    def test_generates_valid_explanation(self):

        answer = generate_explanation(
            question="What is hemoglobin?",
            retrieved_passages=self.reference,
            language="English",
            client=self.fake_client
        )

        self.assertEqual(
            answer["simple_explanation"],
            self.expected_answer["simple_explanation"]
        )

    def test_restricts_report_fields_and_redacts_question(self):

        generate_explanation(
            question="Patient Name: Ahmad Khan, phone 03001234567. Explain CBC.",
            retrieved_passages=self.reference,
            language="English",
            report_results=[{
                "Test": "Hemoglobin",
                "Result": "12.6",
                "Unit": "g/dL",
                "Reference range": "12.5-16",
                "patient_name": "Ahmad Khan",
                "Original OCR line": "Patient Ahmad Khan"
            }],
            client=self.fake_client
        )

        payload = json.loads(
            self.calls[-1]["messages"][1]["content"]
        )

        self.assertNotIn(
            "Ahmad Khan",
            json.dumps(payload)
        )

        self.assertNotIn(
            "03001234567",
            json.dumps(payload)
        )

        report_fields = payload["selected_report_results"][0]

        self.assertNotIn("patient_name", report_fields)
        self.assertNotIn("Original OCR line", report_fields)

    def test_rejects_empty_question(self):

        with self.assertRaises(ValueError):

            generate_explanation(
                question="",
                retrieved_passages=self.reference,
                client=self.fake_client
            )


if __name__ == "__main__":
    unittest.main()
