"""Find chunk IDs for writing golden test questions.

Usage:  python eval/find_chunks.py composition turnover
Shows every chunk containing ALL the given words (case-insensitive).
"""
import json
import sys
from pathlib import Path

words = [w.lower() for w in sys.argv[1:]]
if not words:
    sys.exit("Give one or more words, e.g.: python eval/find_chunks.py composition turnover")

chunks = [json.loads(line) for line in Path("data/index/chunks.jsonl").open(encoding="utf-8")]
hits = [c for c in chunks if all(w in (c["question"] + " " + c["answer"]).lower() for w in words)]

for c in hits[:15]:
    print(f"\n[{c['id']}]  page {c['page']}  ({c['doc_date']})")
    print(f"Q: {c['question']}")
    print(f"A: {c['answer'][:300]}{'...' if len(c['answer']) > 300 else ''}")
print(f"\n{len(hits)} match(es){' (showing 15)' if len(hits) > 15 else ''}")