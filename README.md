# Vari

![tests](https://github.com/trijal-s/vari/actions/workflows/tests.yml/badge.svg)

**A GST question-answering assistant for small shop owners in India, built as a measured RAG system.**

Ask a question in everyday words ("I sell goods but also do small repair work. Can I still use the composition scheme?") and Vari answers from official GST FAQs, cites the exact FAQ it used, prefers the newer rule when old and new documents disagree, and says "I couldn't find this" instead of guessing.

> Status: retrieval is built and evaluated. Answers work in a Streamlit app, over an HTTP API, and in a chat widget for any website. The full answer evaluation is in progress.

Vari also powers the GST answers in [Kanakku](https://github.com/trijal-s/kanakku), an agent for a shop's accounts.

## Results

Every change was measured on a hand-reviewed set of 51 questions (46 answerable, 5 that should be refused).

| Retrieval step | hit@1 | hit@5 | MRR |
|---|---|---|---|
| Vector search (multilingual-e5-small) | 27% | 51% | 0.37 |
| + Keyword search, fused with RRF | 30% | 61% | 0.44 |
| + Cross-encoder reranker (MiniLM) | 26% | 74% | 0.46 |
| + Freshness map (prefer newer rules) | **33%** | **76%** | **0.50** |

- **Freshness:** the outdated answer was ranked first in 6 of 7 "old vs new rule" questions; after the fix, 1 of 7.
- **Saying "I don't know":** reranker scores separate unanswerable questions (all below -5.6) from answerable ones (average +2.1), so Vari can refuse before calling the LLM.
- **Quality ceiling:** a larger reranker (bge-reranker-v2-m3) reaches 83% hit@5 but takes about 60 seconds per question on CPU, so the small model is used for the demo.

hit@5 = share of questions where a correct chunk is in the top 5 sent to the LLM. MRR = how high the first correct chunk ranks.

## How it works

```mermaid
flowchart LR
    Q[Question] --> V[Vector search<br/>e5-small]
    Q --> K[Keyword search<br/>BM25]
    V --> F[RRF fusion<br/>top 30]
    K --> F
    F --> R[Cross-encoder<br/>reranker]
    R --> N[Freshness map<br/>newer rule first]
    N --> T{Top score<br/>above threshold?}
    T -- no --> X[I couldn't find this]
    T -- yes --> L[LLM answers from<br/>top 5, with citations]
    L --> A[Answer + sources]
```

1. **Ingestion and chunking:** three official FAQ PDFs (2017, 2018, 2025) are split into one question-and-answer pair per chunk, with source, date, chapter and page. 1,245 chunks, validated against the counts each document states.
2. **Hybrid search:** vector search finds similar meaning; BM25 finds exact terms like form names. Reciprocal rank fusion merges the two lists by rank.
3. **Reranking:** a cross-encoder reads the question and each candidate together and re-sorts the top 30.
4. **Freshness:** a reviewed map links each 2017 FAQ to the 2018 FAQ that asks the same question. The newer one is placed first; the old one stays behind it so the answer can say what changed.
5. **Answering:** Gemini answers only from the top 5 chunks and cites each fact. If retrieval is not confident, Vari refuses without calling the LLM; if the sources do not answer, the prompt makes the model refuse. Ollama is the fallback when Gemini is unavailable.

## Engineering decisions

- **Measure before fixing.** Misses were split into "never retrieved" (6) and "retrieved but ranked low" (6), which need different fixes. A bigger candidate pool gave no gain, so it was not kept.
- **Relevance is not currency.** The reranker made freshness worse: short, direct 2017 answers look very relevant. Freshness is handled separately with document dates.
- **Embeddings miss negation.** "Trader NOT opting for composition" matched "person opting" with 0.97 similarity, between two correct matches, so no threshold could separate them. The freshness map is reviewed by hand.
- **Quality vs latency.** Capping the large reranker at 512 tokens kept identical quality and cut its time by a third; model size was the rest.
- **Honest evaluation.** Labels were reviewed only for misses, which biases scores upward, so results are reported before and after. Chunks were never added to labels just because the test set pointed at them.
- **The judge needs the same rules as the system.** Hand-checking the LLM judge found it disagreed with the answer prompt on what counts as "faithful".

Full write-ups: [chunking](docs/chunking-notes.md), [golden set](docs/golden-set-notes.md), [retrieval](docs/retrieval-notes.md).

## Evaluation

- **Retrieval** (`eval/eval_retrieval.py`): hit@1, hit@5, recall@5, MRR, split by question type and author, plus freshness and refusal checks.
- **Answers** (`eval/eval_answers.py`): code checks for refusals and citations; an LLM judge for correctness, faithfulness and whether the first sentence answers the question. Temporary API failures are retried with backoff; failed questions are reported, not scored.
- **Golden set** (`eval/golden.jsonl`): paraphrase, freshness, multi-chunk and unanswerable questions, written in everyday shop-owner language, with gold and outdated chunk ids.

## Run it

Requires Python 3.11+.

```bash
python -m venv venv
source venv/bin/activate          # Windows: .\venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env              # add your GEMINI_API_KEY
```

Download the three PDFs listed in [`data/sources.md`](data/sources.md) into `data/raw/`, then:

```bash
export PYTHONPATH=src             # Windows: $env:PYTHONPATH = "src"
python -m vari.chunking           # build chunks
python -m vari.embeddings         # build the vector index
python -m vari.freshness          # build the freshness map
python -m vari.answer "Do small shops in the composition scheme file returns every month?"
```

Evaluate:

```bash
python eval/eval_retrieval.py fresh
python eval/eval_answers.py --name v1
```

### Try it

Streamlit app:

```bash
streamlit run app/streamlit_app.py
```

HTTP API and website chat widget (this is also how Kanakku calls Vari):

```bash
uvicorn vari.api:app --port 8000
```

Open http://localhost:8000 for a sample shop page with the widget, or call the API directly:

```bash
curl -X POST http://localhost:8000/ask -H "Content-Type: application/json" -d '{"question": "Can a composition dealer charge GST on the bill?"}'
```

To add the widget to any page, include one script tag pointing at the API:

```html
<script src="vari-widget.js" data-api="https://your-server/ask"></script>
```

## Project layout

```
src/vari/     ingest, chunking, embeddings, retrieval, keyword, hybrid, rerank, freshness, answer, api
app/          Streamlit app
web/          chat widget (vari-widget.js) and a sample page
tests/        pytest tests, run in GitHub Actions
eval/         golden set, retrieval and answer evaluation, label checks
docs/         engineering notes
data/         sources.md (PDFs and the index are not committed)
```

## Roadmap

- [x] Chunking with validation
- [x] Golden set with label review
- [x] Hybrid search, reranking, freshness
- [x] Answers with citations and refusal
- [x] Streamlit demo
- [x] HTTP API and website chat widget
- [x] Tests in CI (GitHub Actions)
- [ ] Answer evaluation baseline and prompt v2
- [ ] Evaluation in CI
- [ ] Query rewriting for everyday wording
- [ ] Tamil questions

## Limitations

- **Dated sources:** the documents are from 2017, 2018 and 2025. Rules may have changed since; Vari is not tax advice.
- **Everyday wording:** questions worded far from the documents (for example "my small crochet business") can still miss the right chunk. Query rewriting is the planned fix.
- **Refusal threshold:** tuned on only 5 unanswerable questions, so it is fragile; a strict prompt rule acts as a second layer.
- **Answers vary between runs:** the Gemini model used ignores temperature, so evaluations need repeated runs to trust small differences.
- **Judge bias:** the LLM judge is the same model family as the answer model and may favour its style; its verdicts are spot-checked by hand.
- **Latency:** about 13-19 seconds per answer on a laptop CPU (reranker ~5 s, LLM ~8-14 s). Streaming would improve how fast it feels.
- **Free-tier limits:** Gemini rate limits and 503s can interrupt long evaluations; the eval retries network errors and resumes where it stopped.
- **English only for now:** Tamil questions are planned.
- **Label review:** labels were reviewed only for misses, which biases scores upward; results are reported before and after.