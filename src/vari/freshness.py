"""Freshness: when an old chunk asks the same question as a newer one, prefer the newer one."""
import json
from pathlib import Path

import numpy as np

from vari.embeddings import get_model, load_chunks

INDEX = Path("data/index")
MAP_FILE = INDEX / "supersedes.json"
GOLDEN = Path("eval/golden.jsonl")
OLD_SOURCE = "gst_traders_faq.pdf"
THRESHOLD = 0.96

# Reviewed by hand: high similarity, different meaning
REJECTED = {
    "gst_traders_faq:ch1:q3": "NOT opting vs opting for composition (negation)",
    "gst_traders_faq:ch1:q4": "GSTR-1 vs GSTR 4 (different form)",
}


def field(chunk, name):
    return chunk[name] if isinstance(chunk, dict) else getattr(chunk, name)


def embed_questions(texts):
    # same prefix on both sides: we compare question to question
    return get_model().encode(
        [f"query: {t}" for t in texts], normalize_embeddings=True, batch_size=32
    )


def build_map(threshold: float = THRESHOLD) -> dict:
    chunks = load_chunks()
    old = [c for c in chunks if field(c, "source") == OLD_SOURCE]
    old_date = field(old[0], "doc_date")
    new = [c for c in chunks if field(c, "doc_date") > old_date]

    old_vecs = embed_questions([field(c, "question") for c in old])
    new_vecs = embed_questions([field(c, "question") for c in new])
    sims = old_vecs @ new_vecs.T

    print(f"Best newer match for each of {len(old)} old chunks (threshold {threshold}):\n")
    mapping, rows = {}, []
    for i, c in enumerate(old):
        j = int(np.argmax(sims[i]))
        score = float(sims[i, j])
        rows.append((score, c, new[j]))
        if score >= threshold and field(c, "id") not in REJECTED:
            mapping[field(c, "id")] = {"newer": field(new[j], "id"), "score": round(score, 3)}

    for score, o, n in sorted(rows, key=lambda r: r[0], reverse=True):
        oid = field(o, "id")
        if oid in REJECTED:
            mark = "REJECT"
        elif score >= threshold:
            mark = "KEEP  "
        else:
            mark = "      "
        print(f"{mark} {score:.3f}  {oid}  ->  {field(n, 'id')}")
        if oid in REJECTED:
            print(f"        reason: {REJECTED[oid]}")
    MAP_FILE.write_text(json.dumps(mapping, indent=2), encoding="utf-8")
    print(f"\nSaved {len(mapping)} replacements to {MAP_FILE}")
    return mapping


def check_against_golden(mapping: dict) -> None:
    """Our freshness questions say which old chunk should lose to which new one."""
    print("\n=== Check against golden freshness questions ===")
    for line in GOLDEN.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        q = json.loads(line)
        if q["type"] != "freshness":
            continue
        for old_id in q["outdated_chunk_ids"]:
            got = mapping.get(old_id, {}).get("newer")
            ok = "OK  " if got in q["gold_chunk_ids"] else "MISS"
            print(f"  {ok} {q['id']}: {old_id} -> {got}   (gold: {q['gold_chunk_ids']})")


def prefer_newer(hits, newer, by_id):
    """Put each old chunk's newer version right before it; keep the old one after."""
    ordered = []
    for chunk, score in hits:
        replacement = newer.get(field(chunk, "id"))
        if replacement:
            ordered.append((by_id[replacement], score))
        ordered.append((chunk, score))
    seen, result = set(), []
    for chunk, score in ordered:
        cid = field(chunk, "id")
        if cid not in seen:
            seen.add(cid)
            result.append((chunk, score))
    return result


class FreshSearch:
    def __init__(self, base=None):
        if base is None:
            from vari.rerank import RerankSearch
            base = RerankSearch()
        self.base = base
        mapping = json.loads(MAP_FILE.read_text(encoding="utf-8"))
        self.newer = {old: v["newer"] for old, v in mapping.items()}
        self.by_id = {field(c, "id"): c for c in load_chunks()}

    def search(self, question: str, k: int = 5):
        hits = self.base.search(question, k=k)
        return prefer_newer(hits, self.newer, self.by_id)[:k]


if __name__ == "__main__":
    check_against_golden(build_map())