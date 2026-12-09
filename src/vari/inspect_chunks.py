"""Find the edge cases in chunking: gaps in numbering, chapter jumps, and huge chunks."""
import json
from pathlib import Path

chunks = [json.loads(line) for line in Path("data/index/chunks.jsonl").open(encoding="utf-8")]

# 1. Gaps in the 2025 numbering: which question numbers are missing?
numbers = sorted(c["question_no"] for c in chunks if c["source"] == "gst_rate_changes_2025.pdf")
missing = sorted(set(range(1, max(numbers) + 1)) - set(numbers))
print("2025 missing question numbers:", missing)

# 2. Where does each 2018 chapter start? An extra chapter shows up as an odd restart.
doc = [c for c in chunks if c["source"] == "gst_faq_2018.pdf"]
print("\n2018 chapter starts:")
for prev, cur in zip(doc, doc[1:]):
    if cur["chapter"] != prev["chapter"]:
        print(f"  ch{cur['chapter']} starts at page {cur['page']} "
              f"(after q{prev['question_no']} -> q{cur['question_no']})")

# 3. The longest chunk: what's inside?
longest = max(chunks, key=lambda c: len(c["answer"].split()))
print(f"\nLongest: {longest['id']} (page {longest['page']})")
print("Q:", longest["question"])
print("A (first 600 chars):", longest["answer"][:600])