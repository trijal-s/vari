"""Rerank hybrid results with a cross-encoder (reads question + chunk together)."""
import sys

from sentence_transformers import CrossEncoder

from vari.embeddings import chunk_text
from vari.hybrid import HybridSearch

import os

MODEL_NAME = os.getenv("RERANK_MODEL", "cross-encoder/ms-marco-MiniLM-L-6-v2")
CANDIDATES = int(os.getenv("RERANK_CANDIDATES", "30"))  


class RerankSearch:
    def __init__(self, base=None, model_name: str = MODEL_NAME, candidates: int = CANDIDATES):
        self.base = base or HybridSearch()
        self.model = CrossEncoder(model_name, max_length=512)
        self.candidates = candidates
        print(f"Reranker: {model_name} | candidates: {candidates}")

    def search(self, question: str, k: int = 5):
        hits = self.base.search(question, k=self.candidates)
        chunks = [chunk for chunk, _ in hits]
        scores = self.model.predict([(question, chunk_text(c)) for c in chunks])
        ranked = sorted(zip(chunks, scores), key=lambda pair: pair[1], reverse=True)
        return [(chunk, float(score)) for chunk, score in ranked[:k]]


if __name__ == "__main__":
    question = " ".join(sys.argv[1:])
    for chunk, score in RerankSearch().search(question):
        cid = chunk["id"] if isinstance(chunk, dict) else chunk.id
        q = chunk["question"] if isinstance(chunk, dict) else chunk.question
        print(f"{score:7.2f}  [{cid}]  {q[:90]}")