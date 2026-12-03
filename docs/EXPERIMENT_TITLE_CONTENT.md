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
