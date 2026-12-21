"""Score Vari's final answers on the golden set: code checks + LLM judge."""
import argparse
import json
import os
import time
from pathlib import Path

from langchain.chat_models import init_chat_model
from pydantic import BaseModel, Field

from vari.answer import Vari, format_sources

GOLDEN = Path("eval/golden.jsonl")
RESULTS = Path("eval/results")

JUDGE_PROMPT = """You are grading an answer from a GST help assistant for small shop owners. Be strict.

Question:
{question}

Reference answer (what an expert expects):
{reference}

Sources the assistant was given:
{sources}

Assistant's answer:
{answer}

Grade the assistant's answer:
- correct: true if it agrees with the key facts of the reference answer and does not contradict it. Extra correct detail is fine. If the reference describes a rule change, the answer must follow the newer rule.
- faithful: true only if every factual claim is supported by the sources. New facts, numbers or advice that are not in the sources make it false.
- direct: true if the first sentence directly answers the question (yes, no, a number, or a short answer).
- reason: one short sentence naming the main problem, or "ok"."""


class Grade(BaseModel):
    correct: bool = Field(description="Agrees with the reference answer's key facts")
    faithful: bool = Field(description="Every claim is supported by the sources")
    direct: bool = Field(description="First sentence directly answers the question")
    reason: str = Field(description="Main problem in one sentence, or 'ok'")


def build_judge():
    model = os.getenv("JUDGE_MODEL") or os.getenv("CHAT_MODEL", "google_genai:gemini-3.8-flash")
    kwargs = {}
    if model.startswith("google_genai"):
        kwargs.update(api_key=os.getenv("GEMINI_API_KEY"), timeout=60, max_retries=3)
    return init_chat_model(model, **kwargs).with_structured_output(Grade)


def pct(rows, key):
    return 100 * sum(bool(r[key]) for r in rows) / len(rows) if rows else 0.0

CODE_ERRORS = (NameError, TypeError, AttributeError, KeyError, ImportError, SyntaxError)


def with_retry(fn, attempts: int = 4, first_wait: float = 15):
    """Retry temporary API/network failures with growing waits. Code errors fail immediately."""
    wait = first_wait
    for attempt in range(1, attempts + 1):
        try:
            return fn()
        except CODE_ERRORS:
            raise
        except Exception as e:  # noqa: BLE001
            if attempt == attempts:
                raise
            print(f"    attempt {attempt} failed ({str(e)[:70]}...), waiting {wait:.0f}s")
            time.sleep(wait)
            wait *= 2


def evaluate(name: str, runs: int, limit: int | None, pause: float) -> None:
    golden = [json.loads(l) for l in GOLDEN.read_text(encoding="utf-8").splitlines() if l.strip()]
    if limit:
        golden = golden[:limit]
    vari, judge = Vari(), build_judge()

    RESULTS.mkdir(parents=True, exist_ok=True)
    partial = RESULTS / f"answers_{name}.partial.jsonl"
    done = {}
    if partial.exists():
        for line in partial.read_text(encoding="utf-8").splitlines():
            r = json.loads(line)
            if "error" not in r:
                done[(r["run"], r["id"])] = r
    rows = list(done.values())
    if done:
        print(f"Resuming: {len(done)} answers already done")

    def save(row):
        rows.append(row)
        with partial.open("a", encoding="utf-8") as f:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")

    for run in range(runs):
        for i, q in enumerate(golden, start=1):
            if (run, q["id"]) in done:
                continue
            try:
                start = time.perf_counter()
                ans = with_retry(lambda: vari.ask(q["question"]))
                seconds = time.perf_counter() - start
            except Exception as e:  # noqa: BLE001
                save({"id": q["id"], "run": run, "type": q["type"], "error": str(e)[:200]})
                print(f"run {run + 1} [{i}/{len(golden)}] ERR {q['id']}: {str(e)[:80]}")
                continue

            unanswerable = q["type"] == "unanswerable"
            row = {
                "id": q["id"], "run": run, "type": q["type"], "author": q.get("author", "?"),
                "question": q["question"], "answer": ans.text, "cited": ans.cited,
                "refused": ans.refused, "top_score": round(ans.top_score, 2),
                "seconds": round(seconds, 1), "refusal_ok": ans.refused == unanswerable,
            }
            if not unanswerable:
                gold = set(q["gold_chunk_ids"])
                row["cited_gold"] = any(c in gold for c in ans.cited)
                row["cited_outdated_only"] = (
                    bool(set(ans.cited) & set(q["outdated_chunk_ids"])) and not row["cited_gold"]
                )
                if ans.refused:
                    row.update(correct=False, faithful=True, direct=False,
                               reason="refused an answerable question")
                else:
                    sources = format_sources([(vari.search.by_id[c], 0) for c in ans.retrieved])
                    prompt = JUDGE_PROMPT.format(
                        question=q["question"], reference=q["reference_answer"],
                        sources=sources, answer=ans.text,
                    )
                    try:
                        grade = with_retry(lambda: judge.invoke(prompt))
                        row.update(correct=grade.correct, faithful=grade.faithful,
                                   direct=grade.direct, reason=grade.reason)
                    except Exception as e:  # noqa: BLE001
                        row["error"] = f"judge: {str(e)[:200]}"
            save(row)
            flag = "ERR" if "error" in row else ("ok " if row["refusal_ok"] and row.get("correct", True) else "!! ")
            print(f"run {run + 1} [{i}/{len(golden)}] {flag} {q['id']} ({seconds:.1f}s)")
            if pause:
                time.sleep(pause)

    report(name, rows)
def report(name: str, rows: list) -> None:
    errors = [r for r in rows if "error" in r]
    if errors:
        print(f"\n{len(errors)} question(s) failed with errors and are NOT scored: "
              f"{[r['id'] for r in errors]}")
    rows = [r for r in rows if "error" not in r]
    answerable = [r for r in rows if r["type"] != "unanswerable"]
    answered = [r for r in answerable if not r["refused"]]
    unanswerable = [r for r in rows if r["type"] == "unanswerable"]

    summary = {
        "correct": pct(answerable, "correct"),
        "faithful": pct(answered, "faithful"),
        "direct": pct(answered, "direct"),
        "cited_gold": pct(answerable, "cited_gold"),
        "cited_outdated_only": pct(answerable, "cited_outdated_only"),
        "answered_answerable": pct(answerable, "refusal_ok"),
        "refused_unanswerable": pct(unanswerable, "refusal_ok"),
        "avg_seconds": sum(r["seconds"] for r in rows) / len(rows),
    }
    print(f"\n=== answers: {name} ({len(rows)} rows) ===")
    print(f"correct {summary['correct']:.0f}%   faithful {summary['faithful']:.0f}%   "
          f"direct {summary['direct']:.0f}%   cited gold {summary['cited_gold']:.0f}%")
    print(f"answered answerable {summary['answered_answerable']:.0f}%   "
          f"refused unanswerable {summary['refused_unanswerable']:.0f}%   "
          f"cited outdated only {summary['cited_outdated_only']:.0f}%   "
          f"avg {summary['avg_seconds']:.1f}s per question")

    for t in sorted({r["type"] for r in answerable}):
        group = [r for r in answerable if r["type"] == t]
        print(f"  type:{t:<12} n={len(group):<3} correct {pct(group, 'correct'):.0f}%   "
              f"faithful {pct([r for r in group if not r['refused']], 'faithful'):.0f}%")

    print("\nProblems:")
    for r in rows:
        problems = [k for k in ("correct", "faithful", "direct") if k in r and not r[k]]
        if not r["refusal_ok"]:
            problems.insert(0, "refusal")
        if problems:
            print(f"  {r['id']} run{r['run'] + 1}: {', '.join(problems)} | {r.get('reason', '')}")
            print(f"      {r['answer'][:160]!r}")

    RESULTS.mkdir(parents=True, exist_ok=True)
    out = RESULTS / f"answers_{name}.json"
    out.write_text(json.dumps({"name": name, "summary": summary, "rows": rows},
                              indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"\nSaved {out}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--name", default="v1", help="label for this run, e.g. the prompt version")
    parser.add_argument("--runs", type=int, default=1, help="repeat each question (LLM output varies)")
    parser.add_argument("--limit", type=int, help="only the first N questions (quick test)")
    parser.add_argument("--pause", type=float, default=0, help="seconds between questions (rate limits)")
    args = parser.parse_args()
    evaluate(args.name, args.runs, args.limit, args.pause)