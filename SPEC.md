# Statute — Product Spec (v0.1, Day 2 draft)

> General information about UK legislation, **not legal advice**.

## 1. Problem
People ask plain-English questions about UK law ("Can I return faulty goods after
30 days?") and get answers from blogs and chatbots that are uncited, out of date,
or invented. The law itself is public on legislation.gov.uk but hard to navigate.

## 2. Users
Non-lawyers (consumers, employees, small-business owners) who want to find **which
provision applies** and read it themselves. Not lawyers needing case law.

## 3. What Statute does
1. Takes a plain-English question.
2. Retrieves relevant provisions from a local index of legislation.gov.uk Acts.
3. Answers in plain English. **Every factual claim cites a provision**:
   Act, year, chapter number, section, version date, URL
   e.g. *Consumer Rights Act 2015 c. 15, s. 9 (version 2026-10-29)
   https://www.legislation.gov.uk/ukpga/2015/15/section/9/2026-10-29*
4. If no retrieved provision supports an answer, it says **"No provision found"**
   (a correct outcome, not a failure).
5. Every answer carries the notice: *General information only, not legal advice.*

## 4. Out of scope
Case law, legal advice on individual circumstances, secondary legislation (v1),
Scottish/NI devolved legislation beyond what UK Acts contain, fine-tuning the model
on statute content (RAG is for facts; fine-tuning only for output form, Huyen Ch. 7).

## 5. Data
- Source: legislation.gov.uk CLML `/data.xml`, Open Government Licence v3.0.
- Unit: provision = one section or schedule paragraph, stable ID from the source
  (`ukpga/2015/15/section/9`), version date (`dct:valid`), extent, status
  (in force / prospective / repealed), and a flag when the Act has unapplied amendments.
- Corpus v0 (Day 2): Consumer Rights Act 2015, Equality Act 2010, Employment Rights Act 1996.
  Day 6: 20+ instruments. Day 12: expand per Eval100 coverage.
- Eval: UK-StatuteCorpus Eval100 in `data/gold/eval100/` — read-only, never tuned against.

## 6. Quality bar (measured, not felt)
| Metric | Meaning | Target |
|---|---|---|
| nDCG@10, MRR@10 | Retrieval ranks the right provisions high | Beat the Day 4 BM25 baseline |
| Citation precision | Share of cited provisions that actually support the claim | ≥ 0.95 |
| Uncited-claim rate | Factual claims with no citation | 0 |
| Correct abstention | "No provision found" when nothing supports an answer | Measured from Day 7 |
| Latency / VRAM / cost per 100 Qs | Day 10 | Recorded |

All numbers go in `evals/RESULTS.md` with date, git hash and config.

## 7. Constraints
Local-first on one RTX 5070 (12 GB; ~10.5 GB free with the display attached):
7–8B generator at Q4 via Ollama, small local embedding + reranker models,
Postgres + pgvector in Docker.

## 8. Risks
- **Stale or wrong version cited** → store version date per provision; show it in every citation.
- **Unapplied amendments** (text not yet updated on legislation.gov.uk) → flag in answer.
- **Prospective / repealed text** retrieved as if in force → status field filters/flags it.
- **Hallucinated citations** → citations may only reference retrieved provision IDs (verified in code).
- **Prompt injection** in retrieved or user text → treated as data (Day 8 tests).

## 9. Open questions (for review)
- Which jurisdictions to prioritise when a provision has different extents?
- Show answers in a CLI only, or a small web UI for the Day 14 demo?
