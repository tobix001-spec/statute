# Corpus expansion v1 (Day 12) — pre-registered 2026-12-03, before any new passage was loaded

**Why:** UK-StatuteCorpus covers 2020–2024 instruments only, so common questions about core older Acts get
"No provision found". User chose four areas (2026-12-03): employment, renting/housing, consumer, data protection.

**What is added** (`scripts/expand_corpus.py`): current revised text from legislation.gov.uk `/data.xml` (OGL v3.0),
one passage per in-force section / schedule paragraph (repealed and prospective provisions skipped), in the corpus's
shape (number, heading, text; title = Act name; source_url = provision URL), embedded exactly like the corpus
(bge-small-en-v1.5, no prefix, normalised). Rows are marked `doc_id = "ext:ukpga:<year>:<chapter>"`.

| Act | Path | Version (dct:valid) |
|---|---|---|
| Employment Rights Act 1996 | ukpga/1996/18 | 2026-10-30 |
| Equality Act 2010 | ukpga/2010/15 | 2026-10-30 |
| Landlord and Tenant Act 1985 | ukpga/1985/70 | 2026-11-06 |
| Housing Act 1988 | ukpga/1988/50 | 2026-10-26 |
| Consumer Rights Act 2015 | ukpga/2015/15 | 2026-10-29 |
| Data Protection Act 2018 | ukpga/2018/12 | 2026-09-30 |

Note: the corpus is a 2020–24 snapshot; these Acts are today's text. The Housing Act 1988 is mid-reform (Renters'
Rights Act 2025): answers cite the version date, and users must check commencement on legislation.gov.uk.

## Keep the expansion only if BOTH hold
1. **Eval100 does not get worse** (all gold passages are in the original corpus, so new passages can only distract):
   adopted system (hybrid RRF + bge-reranker-base) re-run with the expanded collection — nDCG@10 ≥ 0.3850
   (adopted 0.3950 − 0.01) AND the change is not significant (Fisher randomization, p ≥ 0.05) for nDCG@10 and
   Recall@10. First the harness change is checked: re-running without expansion must reproduce 0.3950.
2. **Coverage improves:** `data/curated/qa_expansion_v1.jsonl` (12 questions, 2 per Act, written from the current
   provision text with the expected URL) — run before and after with the same pipeline and scorer. After: ≥ 8/12 pass
   (expected provision cited, required facts present, not abstained).
Otherwise: remove the `ext:` rows and the expansion file, and record why.
