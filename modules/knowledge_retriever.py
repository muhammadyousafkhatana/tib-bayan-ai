"""Multisource RAG index for CBC education and Pakistan-specific DRAP resources."""

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
KNOWLEDGE_BASE_DIR = ROOT / "data" / "knowledge_base"
# Kept for backwards compatibility with code/tests that import this constant.
DOCUMENTS_PATH = KNOWLEDGE_BASE_DIR / "cbc_basics.json"
INDEX_PATH = ROOT / "data" / "index" / "medical_knowledge.faiss"
METADATA_PATH = ROOT / "data" / "index" / "medical_knowledge_metadata.json"
MODEL_NAME = "intfloat/multilingual-e5-small"


def _validate_documents(documents, source_path):
    if not isinstance(documents, list):
        raise ValueError(f"Knowledge file must contain a JSON list: {source_path}")

    required_fields = [
        "id", "title", "topic", "content", "source_title",
        "source_url", "source_organization", "review_status",
    ]
    for position, document in enumerate(documents):
        for field in required_fields:
            if not document.get(field):
                raise ValueError(
                    f"Document {position} in {source_path} is missing {field}"
                )
        if not str(document["source_url"]).startswith("https://"):
            raise ValueError(f"Invalid HTTPS source URL in {source_path}: {document['id']}")
    return documents


def load_knowledge_documents(path=None):
    """Load all curated JSON knowledge files, or one explicitly supplied file."""
    if path is not None:
        selected = Path(path)
        if not selected.exists():
            raise FileNotFoundError(f"Knowledge path not found: {selected}")
        files = sorted(selected.glob("*.json")) if selected.is_dir() else [selected]
    else:
        if not KNOWLEDGE_BASE_DIR.exists():
            raise FileNotFoundError(
                f"Knowledge base directory not found: {KNOWLEDGE_BASE_DIR}"
            )
        files = sorted(KNOWLEDGE_BASE_DIR.glob("*.json"))

    if not files:
        raise ValueError("No JSON knowledge documents were found.")

    combined = []
    seen_ids = set()
    for file_path in files:
        with file_path.open("r", encoding="utf-8") as file:
            records = _validate_documents(json.load(file), file_path)
        for record in records:
            record_id = record["id"]
            if record_id in seen_ids:
                raise ValueError(f"Duplicate knowledge document ID: {record_id}")
            seen_ids.add(record_id)
            combined.append(record)

    if not combined:
        raise ValueError("Knowledge base is empty.")
    return combined


def build_knowledge_index():
    """Rebuild a single FAISS index from all curated knowledge JSON files."""
    import faiss
    import numpy as np
    from sentence_transformers import SentenceTransformer

    documents = load_knowledge_documents()
    print(f"Loading multilingual embedding model: {MODEL_NAME}")
    model = SentenceTransformer(MODEL_NAME, device="cpu")

    passages = []
    for document in documents:
        keywords = document.get("keywords", "")
        jurisdiction = document.get("jurisdiction", "")
        passages.append(
            "passage: "
            f"{document['title']}. Topic: {document['topic']}. "
            f"Jurisdiction: {jurisdiction}. "
            f"{document['content']} {keywords}"
        )

    print(f"Creating embeddings for {len(passages)} knowledge records...")
    embeddings = model.encode(
        passages,
        normalize_embeddings=True,
        convert_to_numpy=True,
        show_progress_bar=True,
    )
    embeddings = np.asarray(embeddings, dtype="float32")

    index = faiss.IndexFlatIP(embeddings.shape[1])
    index.add(embeddings)
    INDEX_PATH.parent.mkdir(parents=True, exist_ok=True)
    faiss.write_index(index, str(INDEX_PATH))

    with METADATA_PATH.open("w", encoding="utf-8") as file:
        json.dump(documents, file, ensure_ascii=False, indent=2)

    print("\nKnowledge index built successfully!")
    print("Knowledge files:", len(sorted(KNOWLEDGE_BASE_DIR.glob("*.json"))))
    print("Documents indexed:", index.ntotal)
    print("Embedding dimensions:", embeddings.shape[1])
    print("Index:", INDEX_PATH)
    print("Metadata:", METADATA_PATH)


class MedicalKnowledgeRetriever:
    """Retrieve educational passages with FAISS cosine-similarity ranking."""

    def __init__(self):
        import faiss
        from sentence_transformers import SentenceTransformer

        if not INDEX_PATH.exists() or not METADATA_PATH.exists():
            raise FileNotFoundError(
                "Medical knowledge index is missing. Run "
                "python scripts/build_knowledge_index.py first."
            )

        print("Loading medical knowledge index...")
        self.model = SentenceTransformer(MODEL_NAME, device="cpu")
        self.index = faiss.read_index(str(INDEX_PATH))
        with METADATA_PATH.open("r", encoding="utf-8") as file:
            self.documents = json.load(file)

        if self.index.ntotal != len(self.documents):
            raise ValueError("FAISS index and metadata document counts do not match.")

    def search(self, query, top_k=4):
        import numpy as np

        if not isinstance(query, str) or not query.strip():
            raise ValueError("Please provide a non-empty search query.")
        if top_k < 1:
            raise ValueError("top_k must be at least 1.")

        vector = self.model.encode(
            ["query: " + query.strip()],
            normalize_embeddings=True,
            convert_to_numpy=True,
        )
        vector = np.asarray(vector, dtype="float32")
        k = min(top_k, self.index.ntotal)
        scores, indices = self.index.search(vector, k)

        results = []
        for score, position in zip(scores[0], indices[0]):
            if position < 0:
                continue
            item = dict(self.documents[int(position)])
            item["similarity_score"] = float(score)
            results.append(item)
        return results
