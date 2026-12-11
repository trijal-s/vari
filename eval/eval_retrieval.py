"""Measure retrieval on the golden set: is the right chunk in the top results?

Metrics (answerable questions only):
  hit@1   the first result is a gold chunk
  hit@5   a gold chunk is somewhere in the top 5
  recall@5  share of gold chunks found in the top 5 (matters for "multi" questions)
  MRR     1 / position of the first gold chunk (1.0 = first, 0.5 = second, 0 = not in top 10)
Freshness: does an OUTDATED chunk rank above the newest gold chunk?
Unanswerable: the best score is recorded, to later set an "I couldn't find this" threshold.
"""
import json
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, "src")
from vari.retrieval import VectorSearch  # noqa: E402
from vari.keyword import KeywordSearch
from vari.hybrid import HybridSearch
from vari.rerank import RerankSearch
from vari.freshness import FreshSearch

GOLDEN = Path("eval/golden.jsonl")
RESULTS = Path("eval/results")
K = 10


def evaluate(searcher, name: str = "vector") -> dict:
    items = [json.loads(line) for line in GOLDEN.open(encoding="utf-8") if line.strip()]
    rows, groups = [], defaultdict(list)
    for item in items:
        results = searcher.search(item["question"], k=K)
        ids = [chunk["id"] for chunk, _ in results]
        row = {"id": item["id"], "type": item["type"], "author": item.get("author", "?"),
               "question": item["question"], "top5": ids[:5], "top_score": round(results[0][1], 3)}
        gold = item["gold_chunk_ids"]
        if gold:
            first = next((rank for rank, i in enumerate(ids, start=1) if i in gold), None)
            row.update(hit1=int(first == 1), hit5=int(first is not None and first <= 5),
                       recall5=len(set(gold) & set(ids[:5])) / len(gold),
                       mrr=1 / first if first else 0.0, gold=gold)
            if item["outdated_chunk_ids"]:
                old = min((ids.index(i) for i in item["outdated_chunk_ids"] if i in ids), default=K)
                new = min((ids.index(i) for i in gold if i in ids), default=K)
                row["outdated_first"] = int(old < new)
            for key in ("all", f"type:{item['type']}", f"author:{row['author']}"):
                groups[key].append(row)
        rows.append(row)

    def summary(group: list[dict]) -> dict:
        n = len(group)
        return {"n": n, **{m: round(sum(r[m] for r in group) / n, 3) for m in ("hit1", "hit5", "recall5", "mrr")}}

    report = {"method": name, "overall": summary(groups["all"]),
              "by_group": {k: summary(v) for k, v in sorted(groups.items()) if k != "all"},
              "freshness_outdated_ranked_first": [r["id"] for r in rows if r.get("outdated_first")],
              "unanswerable_top_scores": {r["id"]: r["top_score"] for r in rows if r["type"] == "unanswerable"},
              "answerable_top_scores_avg": round(sum(r["top_score"] for r in groups["all"]) / len(groups["all"]), 3),
              "misses": [{k: r[k] for k in ("id", "question", "gold", "top5")} for r in groups["all"] if not r["hit5"]],
              "rows": rows}
    RESULTS.mkdir(parents=True, exist_ok=True)
    (RESULTS / f"retrieval_{name}.json").write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    return report


def print_report(report: dict) -> None:
    o = report["overall"]
    print(f"=== {report['method']} search, {o['n']} answerable questions ===")
    print(f"hit@1 {o['hit1']:.0%}   hit@5 {o['hit5']:.0%}   recall@5 {o['recall5']:.0%}   MRR {o['mrr']:.2f}\n")
    for key, s in report["by_group"].items():
        print(f"  {key:<20} n={s['n']:<3} hit@1 {s['hit1']:.0%}   hit@5 {s['hit5']:.0%}   MRR {s['mrr']:.2f}")
    print(f"\nFreshness: outdated chunk ranked above the newer one in: {report['freshness_outdated_ranked_first'] or 'none'}")
    print(f"Top score, answerable questions (average): {report['answerable_top_scores_avg']}")
    print(f"Top score, unanswerable questions: {report['unanswerable_top_scores']}")
    print(f"\nMissed (no gold chunk in top 5): {len(report['misses'])}")
    for miss in report["misses"]:
        print(f"  {miss['id']}: {miss['question'][:70]}")
        print(f"     wanted {miss['gold']}, got {miss['top5'][:3]}")

def make_searcher(method: str):
    if method == "vector":
        return VectorSearch()
    if method == "keyword":
        return KeywordSearch()
    if method == "hybrid":
        return HybridSearch()
    if method == "rerank":
        return RerankSearch()
    if method == "fresh":
        return FreshSearch()
    sys.exit(f"Unknown method '{method}'. Use vector, keyword or hybrid.")


if __name__ == "__main__":
    method = sys.argv[1] if len(sys.argv) > 1 else "vector"
    print_report(evaluate(make_searcher(method), method))


