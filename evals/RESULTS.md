# Eval100 results

Every run is appended by `evals/record_result.py`. Never edit rows by hand.
Metrics are defined in `docs/EVAL100.md`. Baseline = first row.

| Date | Git | Run | Label | nDCG@10 | MRR@10 | MRR@10 (rel=3) | Recall@10 | Config |
|---|---|---|---|---|---|---|---|---|
| 2026-12-01 | `c30a3bd-dirty` | `evals/runs/bm25_v1.json` | BM25 baseline | 0.2781 | 0.4208 | 0.2421 | 0.3400 | `{"system":"bm25","library":"bm25s 0.3.17","k1":1.5,"b":0.75,"text":"content","stopwords":"english","stemmer":null,"k":10}` |
