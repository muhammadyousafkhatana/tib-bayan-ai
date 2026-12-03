import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from modules.knowledge_retriever import MedicalKnowledgeRetriever


TEST_CASES = [
    {
        "language": "English",
        "query": "What does hemoglobin measure?",
        "expected_id": "cbc-003"
    },
    {
        "language": "Urdu",
        "query": "ہیموگلوبن کیا ہوتا ہے؟",
        "expected_id": "cbc-003"
    },
    {
        "language": "Roman Urdu",
        "query": "hemoglobin kya hota hai?",
        "expected_id": "cbc-003"
    },
    {
        "language": "English",
        "query": "What does a complete blood count measure?",
        "expected_id": "cbc-001"
    },
    {
        "language": "Roman Urdu",
        "query": "CBC test mein kya check hota hai?",
        "expected_id": "cbc-001"
    },
    {
        "language": "Urdu",
        "query": "لیبارٹری کی ریفرنس رینج کیوں مختلف ہوتی ہے؟",
        "expected_id": "cbc-009"
    }
]


def main():

    retriever = MedicalKnowledgeRetriever()

    hits = 0

    print("\nTIB BAYAAN AI - Retrieval Evaluation\n")

    for case in TEST_CASES:

        results = retriever.search(
            case["query"],
            top_k=3
        )

        returned_ids = [
            result["id"] for result in results
        ]

        passed = case["expected_id"] in returned_ids

        if passed:
            hits += 1

        print(
            f"{'PASS' if passed else 'REVIEW'} | "
            f"{case['language']} | "
            f"{case['query']}"
        )

        print("Expected:", case["expected_id"])
        print("Retrieved:", returned_ids)
        print("-" * 55)

    print(
        f"\nRecall@3: {hits}/{len(TEST_CASES)} "
        f"({hits / len(TEST_CASES) * 100:.1f}%)"
    )

    print(
        "Any REVIEW result needs inspection and improvement "
        "of the knowledge passages or retrieval behavior."
    )


if __name__ == "__main__":
    main()
