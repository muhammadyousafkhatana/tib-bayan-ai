
import sys
from pathlib import Path

# Make the project root available for imports.
PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from modules.knowledge_retriever import build_knowledge_index


if __name__ == "__main__":

    try:
        build_knowledge_index()

    except Exception as error:

        print("\nKnowledge index creation failed:")
        print(error)

        raise
