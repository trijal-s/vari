import json
from pathlib import Path

GOLDEN = Path("eval/golden.jsonl")
NOTES = Path("docs/golden-set-notes.md")

rows = [json.loads(l) for l in GOLDEN.read_text(encoding="utf-8").splitlines() if l.strip()]
for r in rows:
    if r["id"] == "g013":
        if "gst_faq_2018:ch2:q20" not in r["gold_chunk_ids"]:
            r["gold_chunk_ids"].append("gst_faq_2018:ch2:q20")
        r["reference_answer"] = (
            "Under the 2018 FAQ, a composition taxpayer may supply services up to 10% of the "
            "previous year's turnover in the State or Rs 5 lakh, whichever is higher, by the CGST "
            "(Amendment) Act, 2018. The FAQ notes the implementation date was not yet notified. "
            "The older 2017 FAQ said service suppliers were not eligible."
        )
GOLDEN.write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in rows) + "\n", encoding="utf-8")
print("g013 updated")

note = """
- g013: added gst_faq_2018:ch2:q20 to gold. Its answer includes the services allowance (10% of turnover or Rs 5 lakh) and notes the amendment was not yet in force in Dec 2018. Found while reviewing the freshness map (ch2:q20 is the newer version of traders:q10).
"""
text = NOTES.read_text(encoding="utf-8")
if "g013: added gst_faq_2018:ch2:q20" not in text:
    NOTES.write_text(text + note, encoding="utf-8")
    print("note added")