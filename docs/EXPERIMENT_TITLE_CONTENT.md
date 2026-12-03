# Experiment: title + content indexing (Day 13) — pre-registered 2026-12-03, before any run

**Why (from failure analysis, docs/FAILURE_ANALYSIS.md):** corpus passages are chunks of an instrument; the instrument
title is usually only in chunk 1. Users name the instrument ("Under the Budget (Scotland) Act 2022 …"), but chunks 2..n
of that instrument carry no title, so BM25, the embedder and the reranker cannot tell near-identical instruments apart
(Day 11 log: a Budget Act question cited 4 different Budget Acts). 22% of corpus passages are > 2,000 characters, so
text is cut at 512 tokens; a title placed first always survives the cut.

**Change (one variant, all three components together):** text indexed and scored = `title + "\n" + content`
(no prefix when content already starts with the title — e.g. expansion rows begin with the Act name).
- BM25: index the new text (bm25s k1=1.5 b=0.75, same tokenizer).
- Dense: re-embed the new text with bge-small-en-v1.5 (no prefix, normalised) into a separate table `passages_tc`
  (chunk_id, embedding) with its own HNSW index; production `passages` is not touched.
- Reranker: bge-reranker-base scores (question, new text), max_length 512, top-100 candidates.
- Everything else as adopted: RRF k=60, depth 100, collection = corpus + expansion v1.

**Compared with:** the current production system, `hybrid_rrf_rerank_bge_base_v1_exp_v1` (0.3923 / 0.5584 / 0.3836 / 0.4267).

## Adopt only if ALL hold
1. Eval100 nDCG@10 is higher AND significant (Fisher randomization, p < 0.05).
2. Recall@10 and MRR@10 are not significantly worse (p ≥ 0.05 or higher).
3. No regression on the curated sets with the full pipeline: qa_v1 + injection set total ≥ the last vLLM run (16/23),
   coverage set ≥ 9/12.
Component-level runs (BM25 only, dense only, with and without titles) are **diagnostic only** — they explain the result,
they do not select it. No other variant is tried against Eval100 on Day 13.

If not adopted: keep production as is, record why; `passages_tc` stays until the user confirms dropping it.

## Result (2026-12-03) — NOT ADOPTED
`passages_tc`: 127,858 rows embedded in 316 s. Script: `evals/title_content.py`. Rows in evals/RESULTS.md.

| Run (corpus + expansion) | nDCG@10 | MRR@10 | MRR@10 (rel=3) | Recall@10 |
|---|---|---|---|---|
| BM25, content (diagnostic) | 0.2670 | 0.3983 | 0.2254 | 0.3367 |
| BM25, title + content (diagnostic) | 0.2932 | 0.4265 | 0.2561 | 0.3633 |
| Dense, content (diagnostic) | 0.3152 | 0.4270 | 0.2957 | 0.3600 |
| Dense, title + content (diagnostic) | 0.3583 | 0.5033 | 0.3541 | 0.3933 |
| Hybrid RRF, content | 0.3226 | 0.4805 | 0.2885 | 0.3733 |
| Hybrid RRF, title + content | 0.3494 | 0.4772 | 0.3304 | 0.4133 |
| **Production: hybrid + rerank, content** | **0.3923** | **0.5584** | **0.3836** | **0.4267** |
| **Variant: hybrid + rerank, title + content** | **0.4175** | **0.5875** | **0.4185** | **0.4633** |

- Rule 1 FAILS: +0.025 nDCG@10, but Fisher randomization p = 0.188 (MRR@10 p = 0.398, Recall@10 p = 0.057).
  Per query: 43 better, 25 worse, 32 tied.
- Rule 2 holds (nothing worse). Rule 3 not run — rule 1 already decides it.
- Decision: production keeps content-only indexing. The direction is consistent (every component improves), but
  100 questions cannot show a +0.025 effect at p < 0.05, and the rule was written before the run, so it stands.
- Next step (not done on Day 13, to avoid testing more variants on Eval100): re-test this same variant, unchanged, on a
  larger held-out set (e.g. a second sample of UK-StatuteCorpus questions not in Eval100) with the same rules.
