# Chunking notes: how we split the GST documents

A record of how Vari's chunker was built and debugged: what we checked, what went wrong,
what we tried, and how each problem was fixed.

## The goal

Split three official GST documents into **one chunk per question and answer**, so every
answer stays complete and can be cited with its source, page and date.

| File | Document | Pages | Words |
|---|---|---|---|
| `gst_faq_2018.pdf` | Final GST FAQ, 3rd edition (Dec 2018) | 561 | 125,529 |
| `gst_rate_changes_2025.pdf` | FAQs on the 56th GST Council decisions (Sep 2025) | 10 | 4,591 |
| `gst_traders_faq.pdf` | GST FAQs for traders (pre-July 2017) | 11 | 3,891 |

**Why one Q&A per chunk instead of fixed-size chunks:** FAQs already have a natural
structure. Fixed-size chunks (say, 500 characters) would cut answers in half, and a half
answer can't be cited reliably.

## How we checked the chunker: counts the documents state themselves

We didn't trust the output by eye. We compared it against numbers written **in the
documents**:

| Check | Expected | Source of the expected number |
|---|---|---|
| 2018 chapters | 25 | The foreword: "It contains 25 chapters" |
| 2018 questions | more than 1,000 | The foreword: "more than 1000 questions" |
| 2025 questions | 75 | The official count of the first set of FAQs |
| No gaps in 2025 numbering | 1, 2, 3 ... 75 | Questions are numbered in order |
| Longest chunk | a few hundred words | A single Q&A is rarely longer |

A small script, `src/vari/inspect_chunks.py`, prints these checks after every run:
missing question numbers, where each chapter starts, and the longest chunk.

## Step 1: inspecting the raw data first

Before writing the chunker, `ingest.py` printed page counts, word counts and sample pages.

**Findings:**

- **No OCR needed.** All three PDFs contain real text (only 4 nearly empty pages in 561).
- **One document dominates.** The 2018 FAQ is about 94% of all words, but it's the
  oldest. Search will favour it, so Vari will need to prefer newer documents.
- **Three different question formats:**
  - Traders FAQ and 2018 FAQ: `Q 31.` ... `Ans.`
  - 2025 FAQs: `1. When will the changes ...?` (a number, then a question ending in "?")
- **Text problems:** short broken lines in the 2018 PDF, a page number at the top of every
  page, and lost characters (the "th" in "56th" came out as "56  meeting").
- **Outdated content:** the traders FAQ gives a ₹20 lakh registration threshold and
  compares GST with "the present indirect tax regime", so it was written before GST
  started. Its answers can be wrong today. The 2018 FAQ also mentions rules valid only
  "till 30.09.2019".

**Decision:** store each document's **issue date** in the chunk metadata, so Vari can
prefer newer rules when documents disagree.

| Document | Date stored | Where the date came from |
|---|---|---|
| 2018 FAQ | 2018-12-15 | Foreword: "updated as on 15th December, 2018" |
| 2025 FAQs | 2025-09-03 | "Posted On: 03 SEP 2025" |
| Traders FAQ | 2017-06-30 | Written before GST started on 1 July 2017 |

## Version 1: first chunker

**Approach:**

1. Join each document's pages into one text, because answers cross page breaks.
2. Remove the page number printed at the top of each page.
3. Split with two patterns: `Q n. ... Ans. ...` for the 2018 and traders FAQs, and
   "a numbered line ending in ?" for the 2025 FAQs.
4. Count chapters: when question numbering goes down, a new chapter has started.
5. Give each chunk an ID like `gst_faq_2018:ch1:q32`, plus its page and document date.

**Tested first** on sample text copied from the real PDFs: an answer crossing a page
break, a 4-line question, and numbering restarting at 1. All passed.

**First real run:**

| Check | Expected | Got |
|---|---|---|
| 2018 questions | more than 1,000 | 1,131 ✅ |
| 2018 chapters | 25 | **26** ❌ |
| 2025 questions | 75 | **73** ❌ (missing 60 and 69) |
| Longest chunk | a few hundred words | **1,302 words** ⚠️ |

## Issue 1: a fake 26th chapter

**How we found it:** the chapter count (26) didn't match the foreword (25). The inspection
script printed where each chapter started. Every real chapter restarted at q1, except one:

```
ch26 starts at page 557 (after q9 -> q6)
```

**Root cause:** the PDF itself has a numbering glitch (q9 followed by q6). Our rule
"numbering went down = new chapter" was too eager.

**Fix:** only start a new chapter when numbering goes back to **1**. Because the glitch can
create two questions with the same number in one chapter, a duplicate ID now gets the page
number added (for example `ch25:q6-p557`), so every ID stays unique.

**Result:** 25 chapters ✅

## Issue 2: two 2025 questions missing (q60 and q69)

**How we found it:** the inspection script listed the missing numbers: `[60, 69]`. A
missing question must be hiding inside the previous answer, so we printed the end of the
answers of q59 and q68.

**What we saw:**

- q69 sat in the middle of a line: `...the rate of 18%. 69. Why not make job work...`
  Our pattern only looked for questions at the **start** of a line.
- The answer of q59 contained a **browser print footer**:
  `9/9/25, 12:53 PM Press Release:Press Information Bureau https://... 8/10`.
  The 2025 PDF was made by printing a web page, and the browser added this to every page.
  It is noise in answers, and it can split a question across a page break (q60).

**Fix:**

- Detect numbered questions at a line start **or right after the end of a sentence**.
- Remove the browser footer before splitting.
- To avoid catching ordinary sentences like "the rate is 5. Rates change." as questions,
  a numbered question must reach a "?" soon after its number, and its number must fit
  the sequence (close to the next expected number, or a restart at 1).

**Result:** q60 and q69 found ✅

## Issue 3: two questions merged into one (a 993-word "question")

**How we found it:** two scripts disagreed about the longest chunk.
`chunking.py` (question + answer) said **ch23:q3**, but `inspect_chunks.py` (answer only)
said **ch15:q24**. So ch23:q3's **question** had to be huge. Printing it showed a
993-word question:

```
What is the genesis of GSTN? The requirement of a strong IT Infrastructure was discussed...
```

**Root cause:** this answer has **no "Ans." label**. The pattern kept reading until it found
the next "Ans.", swallowing this answer **and the next question**. That question was
silently lost.

**Fix:** find every question start first, then split each block into question and answer:
at "Ans." when present, otherwise right after the first "?".

**Result:** ch23:q3's question is 6 words ("What is the genesis of GSTN?"), and the 2018
count rose from 1,131 to **1,139**: 8 lost questions recovered ✅

**Also fixed:** "Q" must be a separate word, so "see FAQ 3." is never read as question 3.

## Issue 4: our fix caused a regression (q72 disappeared)

**How we found it:** after the fixes above, the 2025 count was 74, with `[72]` missing.
q72 had been found before, so **our own change broke it**.

**What we tried first (wrong guess):** we assumed q72's "?" was more than 300 characters
after its number, and raised the limit to 500. Nothing changed. We confirmed the edit was
saved, so the guess was simply wrong.

**What actually fixed it: looking at the data.** Printing the end of q71's answer showed:

```
72. . What is the recommended GST rate on beauty and physical well-being services?
```

A **typo in the official document**: an extra dot after the number. The pattern expected
"number, dot, space, capital letter".

**Fix:** allow any mix of dots and spaces after the number:
`(\d{1,3})\.[\s.]+(?=[A-Z])`. Numbers like "5.5%" still don't match.

**Result:** 75 of 75 ✅, no missing numbers.

## Final result

| Check | Expected | Final |
|---|---|---|
| 2018 chapters | 25 | 25 ✅ |
| 2018 questions | more than 1,000 | 1,139 ✅ |
| 2025 questions | 75 | 75 ✅ |
| Missing 2025 numbers | none | none ✅ |
| Merged questions | none | none ✅ |
| Traders FAQ questions | | 31 |
| **Total chunks** | | **1,245** |

The longest chunk (1,078 words, ch15:q24) is **Rule 147**, the legal procedure for
recovering dues by selling a defaulter's property. It's genuinely long, not a merge.

## Known issues to handle later

- **Very long answers** (like Rule 147) match search queries poorly. Plan: "small-to-big"
  retrieval, splitting long answers into smaller pieces for searching, but showing the
  full answer when citing.
- **Missing spaces from PDF extraction**, like "beautyand" and "rate of5%". Keyword search
  (BM25) won't match "beauty" in "beautyand". Vector search should still understand the
  sentence, which is one reason to use hybrid search. To be measured in the search step.
- **Outdated answers** in older documents. Use the stored document dates to prefer newer
  sources.
- **Later sets of 2025 FAQs** (FAQs 2, 3 and 4) aren't added yet.
- **Letters split by spaces**, like "w o u l d be e x e m p t f r o m" (2018 ch1:q20) and
  "t h e c o n s e q u e n c e of n o t f i l i n g" (2018 ch12:q15). Keyword search can't
  match these words.
- **Footnotes mixed into answers.** 2018 ch2:q27 ("Can a composition dealer issue a tax
  invoice?") has the answer "No. 1 Order No. 01/2017-Central Tax dated 13.10.2017": a
  footnote reference got attached.
- **Chapter titles leaking into the last answer of a chapter.** 2018 ch2:q48 ends with
  "***** 3. Registration". Idea: use these to record each chapter's name as metadata.
- **Two questions in one item.** 2025 q72 asks two questions; we split at the first "?", so
  the second question ("What all will be covered under this rate?") sits at the start of
  the answer. Harmless: the full text is still in the chunk.

## Lessons

1. **Inspect the data before designing anything.** The three formats, the footer and the
   outdated thresholds all came from looking at real pages.
2. **Validate against numbers the documents state themselves** (25 chapters, 75 FAQs).
   They turn "looks fine" into a real check.
3. **When something is missing, look where it went.** Missing questions were always hiding
   inside the previous answer.
4. **Look at the data instead of guessing.** The q72 guess (length) was wrong; printing the
   text found the real cause (a typo) in one step.
5. **Re-check everything after every fix.** One fix silently broke q72, the same lesson as
   prompt regressions in StudyMate's evaluation.
6. **Official documents have errors too:** typos, numbering glitches, missing labels and
   print footers. A chunker must be robust to them.