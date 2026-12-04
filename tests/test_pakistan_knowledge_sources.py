import json
import tempfile
import unittest
from pathlib import Path

from modules.knowledge_retriever import load_knowledge_documents


class TestPakistanKnowledgeSources(unittest.TestCase):
    def test_multiple_json_files_are_combined(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            base = {
                "id": "base-1", "title": "CBC overview", "topic": "CBC",
                "content": "CBC source text", "source_title": "CBC source",
                "source_url": "https://example.org/cbc",
                "source_organization": "Example", "review_status": "review",
            }
            pk = {
                "id": "pk-1", "title": "DRAP medicines", "topic": "Pakistan",
                "content": "DRAP source text", "source_title": "DRAP source",
                "source_url": "https://www.dra.gov.pk/",
                "source_organization": "DRAP", "review_status": "official_source_unreviewed",
            }
            (root / "cbc.json").write_text(json.dumps([base]), encoding="utf-8")
            (root / "pakistan.json").write_text(json.dumps([pk]), encoding="utf-8")
            docs = load_knowledge_documents(root)
            self.assertEqual({d["id"] for d in docs}, {"base-1", "pk-1"})

    def test_duplicate_ids_across_files_are_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            row = {
                "id": "duplicate", "title": "A", "topic": "A",
                "content": "Text", "source_title": "Source",
                "source_url": "https://example.org", "source_organization": "Org",
                "review_status": "review",
            }
            (root / "a.json").write_text(json.dumps([row]), encoding="utf-8")
            (root / "b.json").write_text(json.dumps([row]), encoding="utf-8")
            with self.assertRaises(ValueError):
                load_knowledge_documents(root)

    def test_official_records_have_review_flags(self):
        path = Path(__file__).resolve().parents[1] / "data" / "knowledge_base" / "pakistan_medicine_sources.json"
        records = json.loads(path.read_text(encoding="utf-8"))
        self.assertGreaterEqual(len(records), 6)
        for record in records:
            self.assertTrue(record["source_url"].startswith(("https://www.dra.gov.pk/", "https://e.dra.gov.pk/")))
            self.assertEqual(record["review_status"], "official_source_unreviewed")
            self.assertTrue(record["clinical_review_required"])


if __name__ == "__main__":
    unittest.main()
