"""Check the golden test set before using it: valid JSON, required fields, real chunk IDs.

Usage:  python eval/check_golden.py
"""
import json
import sys
from collections import Counter
from pathlib import Path

GOLDEN = Path("eval/golden.jsonl")
CHUNKS = Path("data/index/chunks.jsonl")
REQUIRED = {"id", "question", "gold_chunk_ids", "outdated_chunk_ids", "reference_answer", "type", "topic"}
TYPES = {"paraphrase", "freshness", "multi", "unanswerable"}

chunk_ids = {json.loads(line)["id"] for line in CHUNKS.open(encoding="utf-8")}
problems, items = [], []

for number, line in enumerate(GOLDEN.open(encoding="utf-8"), start=1):
    if not line.strip():
        continue
    try:
        item = json.loads(line)
    except json.JSONDecodeError as error:
        problems.append(f"line {number}: not valid JSON ({error.msg})")
        continue
    items.append(item)
    name = item.get("id", f"line {number}")
    if missing := REQUIRED - item.keys():
        problems.append(f"{name}: missing fields {sorted(missing)}")
        continue
    if item["type"] not in TYPES:
        problems.append(f"{name}: type '{item['type']}' should be one of {sorted(TYPES)}")
    for field in ("gold_chunk_ids", "outdated_chunk_ids"):
        for chunk_id in item[field]:
            if chunk_id not in chunk_ids:
                problems.append(f"{name}: {field} has '{chunk_id}', which is not a real chunk ID")
    if item["type"] == "unanswerable" and item["gold_chunk_ids"]:
        problems.append(f"{name}: an unanswerable question should have no gold chunks")
    if item["type"] != "unanswerable" and not item["gold_chunk_ids"]:
        problems.append(f"{name}: needs at least one gold chunk (or type 'unanswerable')")
    if item["type"] == "freshness" and not item["outdated_chunk_ids"]:
        problems.append(f"{name}: a freshness question should list the outdated chunk(s)")
    if item["type"] == "multi" and len(item["gold_chunk_ids"]) < 2:
        problems.append(f"{name}: a multi question needs 2 or more gold chunks")

for name, count in Counter(i.get("id") for i in items).items():
    if count > 1:
        problems.append(f"{name}: this id is used {count} times")
for text, count in Counter(i.get("question", "").strip().lower() for i in items).items():
    if count > 1:
        problems.append(f"the question '{text[:50]}' appears {count} times")

print(f"{len(items)} questions: " + ", ".join(f"{t} {n}" for t, n in Counter(i.get("type") for i in items).most_common()))
print("Topics: " + ", ".join(f"{t} {n}" for t, n in Counter(i.get("topic") for i in items).most_common()))
if problems:
    print(f"\n{len(problems)} problem(s):")
    for p in problems:
        print("  -", p)
    sys.exit(1)
print("\nAll good ✅")