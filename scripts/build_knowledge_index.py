"""Rebuild the FAISS index from every JSON file in data/knowledge_base."""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from modules.knowledge_retriever import build_knowledge_index


if __name__ == "__main__":
    build_knowledge_index()
