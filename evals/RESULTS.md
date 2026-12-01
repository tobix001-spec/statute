# Eval100 results

Every run is appended by `evals/record_result.py`. Never edit rows by hand.
Metrics are defined in `docs/EVAL100.md`. Baseline = first row.

| Date | Git | Run | Label | nDCG@10 | MRR@10 | MRR@10 (rel=3) | Recall@10 | Config |
|---|---|---|---|---|---|---|---|---|
| 2026-12-01 | `c30a3bd-dirty` | `evals/runs/bm25_v1.json` | BM25 baseline | 0.2781 | 0.4208 | 0.2421 | 0.3400 | `{"system":"bm25","library":"bm25s 0.3.17","k1":1.5,"b":0.75,"text":"content","stopwords":"english","stemmer":null,"k":10}` |
| 2026-12-01 | `e463bcd-dirty` | `evals/runs/dense_bge_small_v1.json` | Dense bge-small (vector only) | 0.3154 | 0.4272 | 0.2958 | 0.3600 | `{"system":"dense","model":"BAAI/bge-small-en-v1.5","query_prefix":true,"store":"pgvector hnsw cosine","hnsw_ef_search":100,"passage_max_tokens":512,"k":10}` |
| 2026-12-01 | `0110bbb-dirty` | `evals/runs/hybrid_rrf_v1.json` | Hybrid RRF k=60 (BM25+dense top-100) | 0.3278 | 0.4907 | 0.2922 | 0.3800 | `{"system":"hybrid_rrf","bm25":"bm25s k1=1.5 b=0.75 english stopwords","dense":"BAAI/bge-small-en-v1.5 pgvector","depth_each":100,"rrf_k":60,"k":10}` |
