"""Step 4: turn chunks and questions into embeddings (lists of numbers that capture meaning).

Model: intfloat/multilingual-e5-small. Free, runs locally, understands Tamil and Hindi too.
E5 models expect a prefix: "passage: " for documents, "query: " for questions.
"""
import json
from pathlib import Path

import numpy as np

MODEL_NAME = "intfloat/multilingual-e5-small"
INDEX = Path("data/index")
_model = None


def get_model():
    global _model
    if _model is None:
        from sentence_transformers import SentenceTransformer  # imported here: slow to load
        _model = SentenceTransformer(MODEL_NAME)
    return _model


def embed_passages(texts: list[str]) -> np.ndarray:
    return get_model().encode([f"passage: {t}" for t in texts], batch_size=32,
                              normalize_embeddings=True, show_progress_bar=True)


def embed_query(text: str) -> np.ndarray:
    return get_model().encode([f"query: {text}"], normalize_embeddings=True)[0]


def load_chunks(path: Path = INDEX / "chunks.jsonl") -> list[dict]:
    return [json.loads(line) for line in path.open(encoding="utf-8")]


def chunk_text(chunk: dict) -> str:
    return f"{chunk['question']}\n{chunk['answer']}"


def build_index() -> None:
    chunks = load_chunks()
    vectors = embed_passages([chunk_text(c) for c in chunks])
    np.save(INDEX / "vectors.npy", vectors.astype(np.float32))
    (INDEX / "vector_ids.json").write_text(json.dumps([c["id"] for c in chunks]), encoding="utf-8")
    print(f"Embedded {len(chunks)} chunks -> {vectors.shape[1]} numbers each, saved to {INDEX}")


if __name__ == "__main__":
    build_index()