"""Hybrid search: combine vector search (meaning) and BM25 (exact words) with
Reciprocal Rank Fusion (RRF).

RRF uses only each chunk's RANK in each list, not its score, so the two very different score
scales (cosine around 0.8 to 0.9, BM25 anywhere from 0 to 30+) never need to be compared.
    rrf(chunk) = sum over lists of 1 / (60 + rank)
"""
from vari.keyword import KeywordSearch
from vari.retrieval import VectorSearch

RRF_K = 60
CANDIDATES = 50  # how deep to look in each list


class HybridSearch:
    def __init__(self, vector: VectorSearch | None = None, keyword: KeywordSearch | None = None):
        self.vector = vector or VectorSearch()
        self.keyword = keyword or KeywordSearch(self.vector.chunks)

    def search(self, question: str, k: int = 5) -> list[tuple[dict, float]]:
        fused, by_id = {}, {}
        for results in (self.vector.search(question, CANDIDATES), self.keyword.search(question, CANDIDATES)):
            for rank, (chunk, _) in enumerate(results, start=1):
                fused[chunk["id"]] = fused.get(chunk["id"], 0.0) + 1 / (RRF_K + rank)
                by_id[chunk["id"]] = chunk
        best = sorted(fused, key=lambda i: -fused[i])[:k]
        return [(by_id[i], fused[i]) for i in best]


if __name__ == "__main__":
    import sys
    question = " ".join(sys.argv[1:]) or "do I need to charge gst on rotis I sell from home?"
    for chunk, score in HybridSearch().search(question):
        print(f"{score:.4f}  [{chunk['id']}]  {chunk['question'][:90]}")