# Retrieval notes

Engineering journal for Vari's retrieval: what we tried, what broke, how we found it, and what we decided.
Golden set: 51 questions (46 answerable, 5 unanswerable). Corpus: 1,245 chunks from 3 GST FAQ PDFs.

## Results at a glance

| Step | hit@1 | hit@5 | recall@5 | MRR | Misses | Time per question | Notes |
|---|---|---|---|---|---|---|---|
| Vector (e5-small) | 27% | 51% | 49% | 0.37 | 22 | fast | 45 questions, before label review |
| Keyword (BM25) | 22% | 51% | - | 0.33 | - | fast | Fails on different questions than vector |
| Hybrid (RRF) | 31% | 58% | 53% | 0.43 | 19 | fast | 45 questions, before label review |
| Hybrid, after label review | 30% | 61% | 55% | 0.44 | 18 | fast | 46 questions |
| + Reranker MiniLM, pool 30 | 26% | 74% | 70% | 0.46 | 12 | ~5 s | **Chosen for the demo** |
| + Reranker MiniLM, pool 50 | 26% | 74% | 70% | 0.46 | 12 | slower | No gain |
| + Reranker bge-m3, pool 30 | 48% | 83% | 77% | 0.62 | 8 | ~90 s | Quality ceiling |
| + bge-m3, max_length 512 | 48% | 83% | 77% | 0.62 | 8 | ~60 s | Same quality, ~1/3 faster |
| + Reranker mmarco (multilingual) | 41% | 72% | 67% | 0.53 | 13 | ~10 s | Weak "I don't know" gap |
| **+ Freshness map (MiniLM)** | **33%** | **76%** | **71%** | **0.50** | **11** | ~5 s | Outdated-first: 6 of 7 down to 1 of 7 |

Times are on a laptop CPU. Note: the last row also includes the g013 label fix, so part of its gain is relabelling.

## 1. Vector search baseline

- Model: `intfloat/multilingual-e5-small` (384 dims), with the required `query:` / `passage:` prefixes.
- No vector database: 1,245 chunks fit in numpy; brute-force cosine is instant.
- **Finding:** unanswerable questions scored 0.81-0.86 vs 0.887 for answerable ones. A similarity threshold cannot detect "I don't know".
- **Finding:** hub chunks (short, generic answers like `ch14:q19`, `ch21:q10`, `ch24:q9`) appear in many unrelated results.

## 2. Keyword search (BM25)

- `rank-bm25` with stopwords and light stemming.
- **Issue:** some PDF text has spaced letters ("e x e m p t"). A first fix merged words wrongly ("exemptfrom"). **Fix:** split spaced letters back into known words using a vocabulary (dynamic programming).
- Same hit@5 as vector (51%) but it **fails on different questions**: a hint that combining them helps.

## 3. Hybrid search (RRF)

- Reciprocal rank fusion: score = sum of 1 / (60 + rank) over both lists, 50 candidates each.
- RRF combines by **rank**, not raw score, because the two methods score on different scales.
- hit@5 51% to 58%.
- **Side effect:** RRF scores are rank-based (~0.03 for every question), so they carry no confidence information.
- **Side effect:** equal weights lost g020, which keyword search alone found.

## 4. Label review

Reviewed the misses by hand to separate real failures from label gaps.

- g032, g001: label gaps (an older chunk answered the question) -> fixed.
- g009, g013, g039: real misses.
- Found and added g051 (2017 vs 2018 give opposite answers on reverse charge).
- **Bias:** auditing only misses pushes scores up, so we report before and after. Rule: a chunk is added only if it answers the question on its own.

## 5. Reranker

- Cross-encoder reads question + chunk together, re-sorts the hybrid top 30.
- MiniLM (`cross-encoder/ms-marco-MiniLM-L-6-v2`): hit@5 61% to 74%, misses 18 to 12.
- **"I don't know" became possible:** unanswerable top scores -5.6 to -10.3 vs answerable average +2.1. A threshold of about -5.0 refuses all 5 unanswerable questions plus g014 (a retrieval failure, where refusing is correct). Tuned on only 5 questions; g045 (-4.37) is close to the edge.
- **Regression:** freshness got worse (outdated chunk first in 6 of 7). The short, direct 2017 traders FAQ looks very relevant. A reranker judges relevance, not whether a rule is current.

### Diagnosis before fixing

For the 12 misses, checked whether the gold chunk was in the 30 candidates at all:

| Cause | Questions | Fix direction |
|---|---|---|
| Reranker's fault (gold in pool) | g013, g035, g037, g038, g039, g048 | Better reranker |
| Recall ceiling (never in pool) | g014, g027, g028, g041, g045, g046 | Better first-stage search, query rewriting |

g035: hybrid had the gold at rank 2 and the small reranker pushed it out of the top 5.

### Reranker experiments

- **Pool 50:** no change. The recall-ceiling chunks are not just outside the pool.
- **bge-reranker-v2-m3:** fixed 5 of 6 "reranker's fault" misses, hit@1 26% to 48%, clean "I don't know" gap (unanswerable <= 0.07 vs answerable average 0.64). But 77 minutes for 51 questions.
- **Cause of slowness:** bge-m3 reads up to 8,192 tokens. Capping `max_length=512` kept identical quality and cut time to 51 minutes. The rest is model size (568M parameters, ~25x MiniLM) on CPU.
- **mmarco-mMiniLMv2 (multilingual):** better hit@1 (41%) but lower hit@5 (72%), and "I don't know" separation got weak (g008 scored -0.21).
- **Process bug:** one run silently used the default model because an environment variable was not set in a new terminal. **Fix:** the reranker now prints its model and pool size on every run. Results without their config cannot be trusted.

**Decision:** MiniLM for the live English demo (best hit@5 among fast models, clean threshold). bge-m3 documented as the ceiling (needs a GPU). Revisit mmarco / bge-m3 for Tamil.

## 6. Freshness

**Problem:** the 2017 traders FAQ and the 2018 FAQ ask many of the same questions with different answers (e.g. reverse charge: 2017 "yes", 2018 "no, removed from 13.10.2017"; turnover limit Rs 75 lakh vs Rs 100 lakh). No reranker fixes this.

**Fix:** a replacement map, built offline.

1. For each of the 31 old chunks, embed its question and find the most similar newer question.
2. Review the matches by eye.
3. At search time, put the newer chunk right before the old one; keep the old one after it so the answer can say what changed.

**What the review found:**

- True matches scored 0.968-1.000. Everything below 0.955 was wrong (e.g. stock transfers vs securities).
- **Traps above the line:** `traders:q3` "trader NOT opting for composition" matched "person opting" at 0.970 (negation); `traders:q4` GSTR-1 matched GSTR 4 at 0.955 (different form). q3 sits between two correct matches (0.973 and 0.968), so **no threshold separates them**. Embeddings capture topic but are weak at negation and exact codes.
- **Decision:** threshold 0.96 + a reviewed reject list. 15 replacements kept. With 31 old chunks, human review is cheap and correct.
- **g001:** the true newer version (`ch2:q17`, "What is composition levy?") is worded too differently to match. Not added by hand, because we only know it from the test set (that would be tuning to the test). Known limitation.
- **g013:** the map linked `traders:q10` to `ch2:q20`, whose answer includes the services allowance (10% of turnover or Rs 5 lakh). Added `ch2:q20` to g013's gold. The same answer notes the amendment was **not yet in force** in Dec 2018: dates inside the text matter, not just the document date.

**Result:** outdated-first 6 of 7 -> 1 of 7 (only g001). Freshness hit@1 14% -> 57%, hit@5 86% -> 100%.

**Side effects to watch:** each inserted newer chunk pushes the 5th result out; multi-question hit@1 dropped from 25% to 0% (4 questions, check which one).

## Lessons

1. Look at the data before trusting any number: chunk counts, label review, the freshness map.
2. Diagnose before fixing: "never retrieved" and "retrieved but ranked low" need different fixes.
3. Change one thing per experiment and log its config.
4. Relevance is not currency. Freshness needs its own handling.
5. Quality vs latency is a real trade-off; measure both.
6. Do not tune to the test set; report before and after when labels change.

## Known issues and next steps

- **Recall ceiling (6 questions):** user wording far from document wording (g009 "my small crochet", g041 "Meesho"). Next: query rewriting, stronger embedding model.
- **g039:** "suppliers charge me" still matches "reverse charge" (false friend).
- **Hub chunks:** `ch8:q32`, `traders:q18`, `ch7:q52`, `ch1:q12` recur in misses.
- **2018 vs 2025:** the freshness map only covers 2017 -> newer; the 2025 rate changes are not mapped yet.
- **"I don't know":** implement the MiniLM threshold (about -5.0) in the answer step; tuned on only 5 questions.
- **Next stage:** generation with citations, then answer evaluation (faithfulness, relevance).