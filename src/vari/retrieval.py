"""Vector search: find the chunks whose meaning is closest to a question.

With 1,245 chunks, comparing the question to every chunk (one matrix multiplication) takes
milliseconds, so no vector database is needed yet.
"""
import json
from pathlib import Path

import numpy as np

from vari.embeddings import INDEX, embed_query, load_chunks


class VectorSearch:
    def __init__(self, index: Path = INDEX, embed=embed_query):
        self.vectors = np.load(index / "vectors.npy")
        ids = json.loads((index / "vector_ids.json").read_text(encoding="utf-8"))
        chunks = {c["id"]: c for c in load_chunks(index / "chunks.jsonl")}
        self.chunks = [chunks[i] for i in ids]
        self.embed = embed

    def search(self, question: str, k: int = 5) -> list[tuple[dict, float]]:
        scores = self.vectors @ self.embed(question)  # cosine similarity (vectors are normalised)
        best = np.argsort(-scores)[:k]
        return [(self.chunks[i], float(scores[i])) for i in best]


if __name__ == "__main__":
    import sys
    question = " ".join(sys.argv[1:]) or "Do I need GST registration for a small shop?"
    for chunk, score in VectorSearch().search(question):
        print(f"{score:.3f}  [{chunk['id']}]  {chunk['question'][:90]}")