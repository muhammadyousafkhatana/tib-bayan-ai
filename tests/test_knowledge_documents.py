
import unittest

from modules.knowledge_retriever import load_knowledge_documents


class TestKnowledgeDocuments(unittest.TestCase):

    def test_documents_load(self):

        documents = load_knowledge_documents()

        self.assertGreaterEqual(len(documents), 10)

    def test_document_ids_are_unique(self):

        documents = load_knowledge_documents()

        ids = [document["id"] for document in documents]

        self.assertEqual(len(ids), len(set(ids)))

    def test_all_documents_have_sources(self):

        documents = load_knowledge_documents()

        for document in documents:

            self.assertTrue(document["source_title"])
            self.assertTrue(
                document["source_url"].startswith("https://")
            )

    def test_documents_have_review_status(self):

        documents = load_knowledge_documents()

        for document in documents:

            self.assertEqual(
                document["review_status"],
                "requires_clinical_review"
            )


if __name__ == "__main__":
    unittest.main()
