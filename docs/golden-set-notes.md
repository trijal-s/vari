
## Label review (after hybrid v2)
Reviewed only the misses (g001, g009, g013, g032, g039). Biased upward -> reporting before/after.
- g013: genuine miss. Top results include outdated traders:q10 ("not eligible"), which contradicts 2018 (services up to 10%/Rs 5 lakh allowed).
- g009: genuine miss. "small" matched small cars/tractors; user wording != "aggregate turnover threshold". Needs query rewriting.
- g039: genuine miss. "suppliers charge me" matched "reverse charge" (false friend). Needs reranker.
- g032: label gap. traders:q16 gives the same answer as ch2:q28 -> added to gold.
- g001: label gap. traders:q7 answers with old Rs 75 lakh limit -> added as outdated, type -> freshness.
- New g051: found while reviewing. traders:q18 (2017: yes, reverse charge) vs ch2:q32 (2018: no, removed 13.10.2017).
Rule: a chunk is added only if it answers the question on its own, not just the topic.

- g013: added gst_faq_2018:ch2:q20 to gold. Its answer includes the services allowance (10% of turnover or Rs 5 lakh) and notes the amendment was not yet in force in Dec 2018. Found while reviewing the freshness map (ch2:q20 is the newer version of traders:q10).
