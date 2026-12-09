"""Look at the suspicious chunks: the 2025 gaps (q60, q69) and the huge 2018 question."""
import json
from pathlib import Path

chunks = [json.loads(line) for line in Path("data/index/chunks.jsonl").open(encoding="utf-8")]

for qno in (71,):
    chunk = next(c for c in chunks if c["source"] == "gst_rate_changes_2025.pdf" and c["question_no"] == qno)
    print(f"\n--- 2025 q{qno}: end of its answer (is q{qno + 1} hiding inside?) ---")
    print(chunk["answer"][-700:])

suspect = next(c for c in chunks if c["id"] == "gst_faq_2018:ch23:q3")
print(f"\n--- 2018 ch23:q3: question is {len(suspect['question'].split())} words long ---")
print("Q (first 500 chars):", suspect["question"][:500])