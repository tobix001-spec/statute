# Eval100 results

Every run is appended by `evals/record_result.py`. Never edit rows by hand.
Metrics are defined in `docs/EVAL100.md`. Baseline = first row.

| Date | Git | Run | Label | nDCG@10 | MRR@10 | MRR@10 (rel=3) | Recall@10 | Config |
|---|---|---|---|---|---|---|---|---|
| 2026-12-01 | `09b8d22-dirty` | `evals/runs/bm25_v1.json` | BM25 baseline | 0.2781 | 0.4208 | 0.2421 | 0.3400 | `{"system":"bm25","library":"bm25s 0.3.17","k1":1.5,"b":0.75,"text":"content","stopwords":"english","stemmer":null,"k":10}` |
| 2026-12-01 | `c646522-dirty` | `evals/runs/dense_bge_small_v1.json` | Dense bge-small (vector only) | 0.3154 | 0.4272 | 0.2958 | 0.3600 | `{"system":"dense","model":"BAAI/bge-small-en-v1.5","query_prefix":true,"store":"pgvector hnsw cosine","hnsw_ef_search":100,"passage_max_tokens":512,"k":10}` |
| 2026-12-01 | `c6fd3ab-dirty` | `evals/runs/hybrid_rrf_v1.json` | Hybrid RRF k=60 (BM25+dense top-100) | 0.3278 | 0.4907 | 0.2922 | 0.3800 | `{"system":"hybrid_rrf","bm25":"bm25s k1=1.5 b=0.75 english stopwords","dense":"BAAI/bge-small-en-v1.5 pgvector","depth_each":100,"rrf_k":60,"k":10}` |
| 2026-12-01 | `08830c7-dirty` | `evals/runs/hybrid_rrf_rerank_bge_base_v1.json` | Hybrid RRF + bge-reranker-base (top-100) | 0.3950 | 0.5684 | 0.3836 | 0.4300 | `{"system":"hybrid_rrf + rerank","candidates":"hybrid_rrf_v1_top100.json","reranker":"BAAI/bge-reranker-base","rerank_depth":100,"max_length":512,"k":10,"rerank_seconds_total":63.6}` |
| 2026-12-03 | `772ed5b-dirty` | `evals/runs/hybrid_rrf_rerank_bge_base_v1_exp_v1.json` | hybrid+rerank, corpus + 6 Acts (expansion v1) | 0.3923 | 0.5584 | 0.3836 | 0.4267 | `{"system":"hybrid_rrf + rerank","candidates":"hybrid_rrf_v1_exp_v1_top100.json","reranker":"BAAI/bge-reranker-base","rerank_depth":100,"max_length":512,"k":10,"rerank_seconds_total":63.5}` |
| 2026-12-03 | `5a7b152-dirty` | `evals/runs/hybrid_rrf_rerank_bge_base_v1_tc_v1.json` | Day 13 title+content (BM25+dense+rerank), corpus+expansion - NOT ADOPTED (p=0.188) | 0.4175 | 0.5875 | 0.4185 | 0.4633 | `{"system":"hybrid_rrf + rerank","text":"title + content (with_title)","candidates":"hybrid_rrf_v1_tc_v1_top100.json","reranker":"BAAI/bge-reranker-base","rerank_depth":100,"max_length":512,"expansion":true,"k":10,"rerank_seconds_total":71.6}` |
| 2026-12-03 | `5a7b152-dirty` | `evals/runs/hybrid_rrf_v1_tc_v1.json` | Day 13 diagnostic: hybrid RRF title+content, no rerank | 0.3494 | 0.4772 | 0.3304 | 0.4133 | `{"system":"hybrid_rrf","text":"title + content (with_title)","bm25":"bm25s k1=1.5 b=0.75 english stopwords","dense":"BAAI/bge-small-en-v1.5 pgvector passages_tc","depth_each":100,"rrf_k":60,"expansion":true,"k":10}` |

> Note (2026-12-03): history was rewritten before the repo went public, to remove personal working files.
> Every commit hash in this file was updated to the new history (same commits, same order, same code).
