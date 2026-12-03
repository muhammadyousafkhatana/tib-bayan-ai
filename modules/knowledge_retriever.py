
import json
from pathlib import Path


ROOT = Path(__file__).resolve().parent.parent

DOCUMENTS_PATH = ROOT / "data" / "knowledge_base" / "cbc_basics.json"
INDEX_PATH = ROOT / "data" / "index" / "medical_knowledge.faiss"
METADATA_PATH = ROOT / "data" / "index" / "medical_knowledge_metadata.json"

MODEL_NAME = "intfloat/multilingual-e5-small"


def load_knowledge_documents(path=DOCUMENTS_PATH):
    """Load and validate medical knowledge records."""

    path = Path(path)

    if not path.exists():
        raise FileNotFoundError(
            f"Knowledge document file not found: {path}"
        )

    with path.open("r", encoding="utf-8") as file:
        documents = json.load(file)

    if not isinstance(documents, list) or not documents:
        raise ValueError("Knowledge base must be a non-empty JSON list.")

    required_fields = [
        "id",
        "title",
        "topic",
        "content",
        "source_title",
        "source_url",
        "source_organization",
        "review_status"
    ]

    seen_ids = set()

    for position, document in enumerate(documents):

        for field in required_fields:
            if not document.get(field):
                raise ValueError(
                    f"Document {position} is missing field: {field}"
                )

        if document["id"] in seen_ids:
            raise ValueError(
                f"Duplicate knowledge document ID: {document['id']}"
            )

        if not document["source_url"].startswith("https://"):
            raise ValueError(
                f"Invalid source URL in document: {document['id']}"
            )

        seen_ids.add(document["id"])

    return documents


def build_knowledge_index():
    """Create embeddings and a FAISS inner-product index."""

    import faiss
    import numpy as np
    from sentence_transformers import SentenceTransformer

    documents = load_knowledge_documents()

    print("Loading multilingual embedding model...")

    model = SentenceTransformer(
        MODEL_NAME,
        device="cpu"
    )

    passages = [
        (
            f"passage: {document['title']}. "
            f"Topic: {document['topic']}. "
            f"{document['content']}"
        )
        for document in documents
    ]

    print("Creating document embeddings...")

    embeddings = model.encode(
        passages,
        normalize_embeddings=True,
        convert_to_numpy=True,
        show_progress_bar=True
    )

    embeddings = np.asarray(
        embeddings,
        dtype="float32"
    )

    dimension = embeddings.shape[1]

    # Normalized vectors + inner product give cosine similarity.
    index = faiss.IndexFlatIP(dimension)

    index.add(embeddings)

    INDEX_PATH.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    faiss.write_index(
        index,
        str(INDEX_PATH)
    )

    with METADATA_PATH.open("w", encoding="utf-8") as file:

        json.dump(
            documents,
            file,
            ensure_ascii=False,
            indent=4
        )

    print("\nKnowledge index created successfully!")
    print("Documents indexed:", index.ntotal)
    print("Embedding dimensions:", dimension)
    print("Index:", INDEX_PATH)
    print("Metadata:", METADATA_PATH)


class MedicalKnowledgeRetriever:
    """Search trusted medical knowledge using vector similarity."""

    def __init__(self):

        import faiss
        from sentence_transformers import SentenceTransformer

        if not INDEX_PATH.exists():
            raise FileNotFoundError(
                "Knowledge index is missing. "
                "Run scripts/build_knowledge_index.py first."
            )

        if not METADATA_PATH.exists():
            raise FileNotFoundError(
                "Knowledge metadata is missing."
            )

        print("Loading medical knowledge index...")

        self.model = SentenceTransformer(
            MODEL_NAME,
            device="cpu"
        )

        self.index = faiss.read_index(str(INDEX_PATH))

        with METADATA_PATH.open("r", encoding="utf-8") as file:
            self.documents = json.load(file)

        if self.index.ntotal != len(self.documents):
            raise ValueError(
                "Index and metadata document counts do not match."
            )

    def search(self, query, top_k=4):

        import numpy as np

        if not isinstance(query, str) or not query.strip():
            raise ValueError("Please provide a non-empty search query.")

        if top_k < 1:
            raise ValueError("top_k must be at least 1.")

        # E5 models use the query: prefix for retrieval queries.
        query_text = "query: " + query.strip()

        query_embedding = self.model.encode(
            [query_text],
            normalize_embeddings=True,
            convert_to_numpy=True
        )

        query_embedding = np.asarray(
            query_embedding,
            dtype="float32"
        )

        number_of_results = min(
            top_k,
            self.index.ntotal
        )

        scores, indices = self.index.search(
            query_embedding,
            number_of_results
        )

        results = []

        for score, position in zip(
            scores[0],
            indices[0]
        ):

            if position < 0:
                continue

            result = dict(self.documents[int(position)])

            # Ranking score, not probability or medical confidence.
            result["similarity_score"] = float(score)

            results.append(result)

        return results
