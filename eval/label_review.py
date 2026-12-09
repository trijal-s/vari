"""Apply the label review after hybrid v2 (see docs/golden-set-notes.md)."""
import json
from pathlib import Path

GOLDEN = Path("eval/golden.jsonl")
NOTES = Path("docs/golden-set-notes.md")

G051 = {
    "id": "g051",
    "question": "i am in composition scheme and i buy some stuff from people who dont have gst registration, do i have to pay the gst for them?",
    "gold_chunk_ids": ["gst_faq_2018:ch2:q32"],
    "outdated_chunk_ids": ["gst_traders_faq:ch1:q18"],
    "reference_answer": "No. The 2018 FAQ says the reverse charge on purchases from unregistered persons under section 9(4) was removed from 13.10.2017 (till 30.09.2019). The older 2017 FAQ said yes, so the newer rule applies.",
    "type": "freshness",
    "topic": "composition",
    "author": "trijal",
}

NOTE_TEXT = """
## Label review (after hybrid v2)
Reviewed only the misses (g001, g009, g013, g032, g039). Biased upward -> reporting before/after.
- g013: genuine miss. Top results include outdated traders:q10 ("not eligible"), which contradicts 2018 (services up to 10%/Rs 5 lakh allowed).
- g009: genuine miss. "small" matched small cars/tractors; user wording != "aggregate turnover threshold". Needs query rewriting.
- g039: genuine miss. "suppliers charge me" matched "reverse charge" (false friend). Needs reranker.
- g032: label gap. traders:q16 gives the same answer as ch2:q28 -> added to gold.
- g001: label gap. traders:q7 answers with old Rs 75 lakh limit -> added as outdated, type -> freshness.
- New g051: found while reviewing. traders:q18 (2017: yes, reverse charge) vs ch2:q32 (2018: no, removed 13.10.2017).
Rule: a chunk is added only if it answers the question on its own, not just the topic.
"""


def add(items: list, value: str) -> None:
    if value not in items:
        items.append(value)


rows = [json.loads(line) for line in GOLDEN.read_text(encoding="utf-8").splitlines() if line.strip()]
by_id = {r["id"]: r for r in rows}

# g032: same answer in the 2017 traders FAQ
add(by_id["g032"]["gold_chunk_ids"], "gst_traders_faq:ch1:q16")

# g001: traders q7 answers, but with the old Rs 75 lakh limit
add(by_id["g001"]["outdated_chunk_ids"], "gst_traders_faq:ch1:q7")
by_id["g001"]["type"] = "freshness"

# g001-g009 were written by me
for n in range(1, 10):
    by_id[f"g{n:03d}"].setdefault("author", "trijal")

# new freshness question found during review
if "g051" not in by_id:
    rows.append(G051)

GOLDEN.write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in rows) + "\n", encoding="utf-8")
print(f"golden.jsonl updated: {len(rows)} questions")

NOTES.parent.mkdir(exist_ok=True)
existing = NOTES.read_text(encoding="utf-8") if NOTES.exists() else ""
if "## Label review (after hybrid v2)" not in existing:
    NOTES.write_text(existing + NOTE_TEXT, encoding="utf-8")
    print("notes appended to", NOTES)
else:
    print("notes already there, skipped")