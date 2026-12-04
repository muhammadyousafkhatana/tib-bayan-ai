import json
import unittest
from types import SimpleNamespace

from modules.explanation_engine import (
    _single_short_paragraph,
    generate_explanation,
)


class TestReportSpecificSummary(unittest.TestCase):
    def setUp(self):
        self.references = [{
            "title": "Hemoglobin",
            "topic": "Hemoglobin",
            "content": "Hemoglobin is a protein in red blood cells that carries oxygen.",
            "source_title": "CBC: MedlinePlus",
            "source_url": "https://medlineplus.gov/lab-tests/complete-blood-count-cbc/",
            "review_status": "requires_clinical_review",
        }]
        self.captured = []
        message = SimpleNamespace(content=json.dumps({
            "summary": "Your uploaded CBC report includes a hemoglobin result of 12.6 gm/dL, within the laboratory range printed on the report. Hemoglobin helps carry oxygen in red blood cells. Please verify the extracted value against the original report. This educational summary is not a diagnosis."
        }))
        response = SimpleNamespace(choices=[SimpleNamespace(message=message)])

        def fake_create(**kwargs):
            self.captured.append(kwargs)
            return response

        self.client = SimpleNamespace(
            chat=SimpleNamespace(
                completions=SimpleNamespace(create=fake_create)
            )
        )

    def test_returns_one_short_summary(self):
        result = generate_explanation(
            question="Summarize only the supplied uploaded CBC report.",
            retrieved_passages=self.references,
            language="English",
            report_results=[{
                "Test": "Hemoglobin",
                "Result": "12.6",
                "Unit": "gm/dL",
                "Reference range": "12.5 - 16",
                "Printed-range comparison": "Within printed range",
                "OCR confidence": "99.9%",
            }],
            client=self.client,
        )
        self.assertTrue(result["summary"])
        self.assertEqual(result["summary"], result["simple_explanation"])
        self.assertLessEqual(len(result["summary"].split()), 95)
        self.assertNotIn("\n", result["summary"])

    def test_request_contains_only_report_rows_and_retrieved_references(self):
        generate_explanation(
            question="Summarize only the supplied uploaded CBC report.",
            retrieved_passages=self.references,
            language="English",
            report_results=[{
                "Test": "Hemoglobin",
                "Result": "12.6",
                "Unit": "gm/dL",
                "Reference range": "12.5 - 16",
                "Printed-range comparison": "Within printed range",
                "Patient name": "Private Person",
                "OCR confidence": "99.9%",
            }],
            client=self.client,
        )
        payload = json.loads(self.captured[-1]["messages"][1]["content"])
        serialized = json.dumps(payload)
        self.assertNotIn("Private Person", serialized)
        self.assertIn("Hemoglobin", serialized)
        self.assertIn("uploaded_report_results_only", serialized)
        self.assertNotIn("Patient name", serialized)

    def test_summary_normalizer_uses_one_paragraph_and_word_limit(self):
        long_text = "First paragraph.\n\n" + "extra words " * 120
        normalized = _single_short_paragraph(long_text)
        self.assertNotIn("\n", normalized)
        self.assertLessEqual(len(normalized.split()), 95)

    def test_rejects_missing_report_rows(self):
        with self.assertRaises(ValueError):
            generate_explanation(
                question="Summarize this report.",
                retrieved_passages=self.references,
                report_results=[],
                client=self.client,
            )


if __name__ == "__main__":
    unittest.main()
