"""Two checks: (1) were missed gold chunks even in the candidates? (2) can a score threshold say 'I don't know'?"""
import json
from pathlib import Path

from vari.hybrid import HybridSearch

GOLDEN = Path("eval/golden.jsonl")
RESULTS = Path("eval/results/retrieval_rerank.json")
POOL = 30


def cid(chunk):
    return chunk["id"] if isinstance(chunk, dict) else chunk.id


golden = [json.loads(l) for l in GOLDEN.read_text(encoding="utf-8").splitlines() if l.strip()]
report = json.loads(RESULTS.read_text(encoding="utf-8"))
missed = {m["id"] if isinstance(m, dict) else m for m in report["misses"]}

# 1) candidate recall
print(f"=== 1. Gold chunk in hybrid top-{POOL} candidates? ===")
hybrid = HybridSearch()
for q in golden:
    if q["id"] not in missed:
        continue
    pool = [cid(c) for c, _ in hybrid.search(q["question"], k=POOL)]
    ranks = {g: (pool.index(g) + 1 if g in pool else None) for g in q["gold_chunk_ids"]}
    found = any(r for r in ranks.values())
    tag = "in pool -> reranker's fault" if found else "NOT in pool -> recall ceiling"
    print(f"  {q['id']}: {ranks}  {tag}")

# 2) threshold
print("\n=== 2. Score threshold ===")
types = {q["id"]: q["type"] for q in golden}
rows = report["rows"]
answerable = sorted((r["top_score"], r["id"]) for r in rows if types[r["id"]] != "unanswerable")
unanswerable = report["unanswerable_top_scores"]
best_unans = max(unanswerable.values())
print(f"  highest unanswerable: {best_unans:.2f}")
print("  lowest answerable:")
for score, qid in answerable[:6]:
    print(f"    {qid}: {score:.2f}")
below = [qid for score, qid in answerable if score <= best_unans]
print(f"  answerable at or below {best_unans:.2f}: {below or 'none - a threshold can separate them'}")