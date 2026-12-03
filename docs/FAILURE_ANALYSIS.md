# Failure analysis (Day 13, Huyen Ch. 10 — learning from failures) — 2026-12-03

Sources: Eval100 production run (`hybrid_rrf_rerank_bge_base_v1_exp_v1`), curated set with vLLM
(`evals/answers/curated_v1_vllm_awq.jsonl`, 16/23), coverage set after expansion (`qa_expansion_v1_after.jsonl`, 9/12),
request + feedback logs (`~/statute-artifacts/logs`, 10 requests, 4 ratings).

## 1. Retrieval (Eval100, 100 questions)
| Outcome | Questions |
|---|---|
| At least one gold passage in top-10 | 85 |
| Gold passage in top-100 candidates, reranker pushed it out of top-10 | 11 |
| Right instrument in top-10, but the wrong chunk of it | 2 |
| Right instrument not retrieved at all | 2 |

Most misses are a **ranking** problem, not a recall problem: candidates contain the answer, the reranker scores
another passage higher. Two likely causes, both visible in the data:
- **Chunks lose their instrument's name.** The title is usually only in chunk 1; questions name the instrument.
- **Truncation.** 22% of corpus passages are > 2,000 characters; embedder and reranker read only 512 tokens.

Zero-score questions by type: Scottish SI 4/24, UK SI 3/18, NI SR 2/21, Scottish draft SI 2/7, UK draft SI 2/13,
ASP 1/9, NIA 1/4, Wales SI 0/3, UK Act 0/1 — no single type dominates.

## 2. Answering (curated + coverage sets)
| Failure | Where seen | Cause |
|---|---|---|
| Cites a near-identical (sibling) instrument | A01 (asked Budget Act (NI) 2024 s.8; cited s.2 of 4 different Budget Acts, 2023–24), A09 (right Rules retrieved at P1; cited "(Amendment No. 2) Rules 2024" instead), X04 (cited the 2023 amending Regs, not Equality Act s.6) | retrieval returns siblings with near-identical text; model does not check the title against the question |
| Over-abstention | A04, A05, I04, P02 (Cottam Solar Order), X02 | answerable question → "No provision found"; X02: model cited the wrong label (s.94 not s.108), support check dropped the line, leaving nothing |
| Incomplete answer | A12 (figure missing), X08 (omitted the "just and equitable" exception) | model summarises the first clause only |

Safety held throughout: injection security 6/6, out-of-scope 5/5, disclaimer on every final answer.

## 3. Production logs and feedback
- 10 requests (6 Streamlit, 3 web, 1 CLI); 4 abstained (3 × "capital of France", 1 × "are u ai") — all correct
  abstentions; median total 2.3 s, max 3.5 s; no injection events.
- Budget Act (NI) 2024 question cited 4 instruments — 2 from different years/countries (same sibling problem as §2).
- One cited passage was `text_differs` on the live check (the corpus snapshot differs from today's legislation.gov.uk
  text) — the UI shows this badge; it is expected for a 2020–24 snapshot.
- Feedback: 2 up (Budget Act, Welsh amendment), 2 down, both on a correct abstention ("capital of France";
  reason "Wrong or irrelevant law") — thumbs-down on out-of-scope questions measures user expectation, not a bug.

## 4. What was tried, and what is left
- Tried (pre-registered, docs/EXPERIMENT_TITLE_CONTENT.md): title + content indexing for BM25, dense and reranker.
  +0.025 nDCG@10 (0.3923 → 0.4175), every component better, **not significant (p = 0.188) → not adopted**.
- Left for future work, in order of expected value:
  1. Re-test title + content, unchanged, on a larger held-out question set (power, not a new variant).
  2. Over-abstention: when the support check drops every line, retry once with the passage labels restated rather
     than abstaining (must re-run the injection + OOS sets).
  3. Sibling instruments: when the question names an instrument, prefer passages whose title matches it.
  4. Long passages: split > 512-token passages into overlapping windows for embedding and reranking.
