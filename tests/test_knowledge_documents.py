import unittest

from modules.knowledge_retriever import load_knowledge_documents


class TestKnowledgeDocuments(unittest.TestCase):
    def setUp(self):
        self.documents = load_knowledge_documents()

    def test_documents_load(self):
        self.assertGreater(len(self.documents), 0)

    def test_document_ids_are_unique(self):
        identifiers = [item["id"] for item in self.documents]
        self.assertEqual(len(identifiers), len(set(identifiers)))

    def test_all_documents_have_sources(self):
        for item in self.documents:
            self.assertTrue(item.get("source_title"))
            self.assertTrue(str(item.get("source_url", "")).startswith("https://"))

    def test_documents_have_review_status(self):
        # CBC knowledge entries and official Pakistani-source records have
        # intentionally different review statuses. None is considered
        # clinically reviewed merely because the source is official.
        allowed = {
            "requires_clinical_review",
            "official_source_unreviewed",
            "manufacturer_source_unreviewed",
        }
        for item in self.documents:
            self.assertIn(item["review_status"], allowed)


if __name__ == "__main__":
    unittest.main()
