"""Day 13 pre-registered experiment (docs/EXPERIMENT_TITLE_CONTENT.md): title + content for BM25, dense and reranker.
Writes, over corpus + expansion:
  evals/runs/hybrid_rrf_rerank_bge_base_v1_tc_v1.json   <- the ONE run the adoption decision uses
  evals/runs/hybrid_rrf_v1_tc_v1.json (+ _top100)        <- fused candidates before reranking
  evals/runs/diag_{bm25,dense}_{content,tc}_exp_v1.json  <- component diagnostics only (explain, never select)"""
import json, time
from collections import defaultdict
from pathlib import Path

import bm25s
import psycopg
from dotenv import dotenv_values
from pgvector.psycopg import register_vector
from sentence_transformers import CrossEncoder, SentenceTransformer

from statute.retrieve import QUERY_PREFIX, with_title

GOLD = Path("data/gold/eval100/uk-statutecorpus_eval100_2020-2024_v1.0.jsonl")
DEPTH, RRF_K, RUNS = 100, 60, Path("evals/runs")
env = dotenv_values(".env")
queries = [json.loads(line) for line in GOLD.open(encoding="utf-8")]
qtext = [q["query"] for q in queries]
db = psycopg.connect(host="127.0.0.1", port=env["POSTGRES_PORT"], user=env["POSTGRES_USER"],
                     password=env["POSTGRES_PASSWORD"], dbname=env["POSTGRES_DB"], autocommit=True)
register_vector(db)
db.execute("SET hnsw.ef_search = 200")
rows = db.execute("SELECT chunk_id, title, content FROM passages ORDER BY chunk_id").fetchall()
ids = [r[0] for r in rows]
text = {"content": {r[0]: r[2] for r in rows}, "tc": {r[0]: with_title(r[1], r[2]) for r in rows}}
print(f"collection: {len(ids):,} passages (corpus + expansion)")


def save(name: str, run: dict, config: dict) -> None:
    (RUNS / f"{name}.json").write_text(json.dumps({"config": config, "run": run}, indent=1))


def bm25_lists(variant: str) -> dict:
    bm = bm25s.BM25(k1=1.5, b=0.75)
    bm.index(bm25s.tokenize([text[variant][i] for i in ids], stopwords="english", show_progress=False),
             show_progress=False)
    idx, _ = bm.retrieve(bm25s.tokenize(qtext, stopwords="english", show_progress=False), k=DEPTH, show_progress=False)
    return {q["qid"]: [ids[i] for i in row] for q, row in zip(queries, idx.tolist())}


embedder = SentenceTransformer("BAAI/bge-small-en-v1.5", device="cuda")
qvecs = embedder.encode([QUERY_PREFIX + t for t in qtext], normalize_embeddings=True)


def dense_lists(table: str) -> dict:
    return {q["qid"]: [r[0] for r in db.execute(f"SELECT chunk_id FROM {table} ORDER BY embedding <=> %s LIMIT %s",
                                                (v, DEPTH)).fetchall()] for q, v in zip(queries, qvecs)}


lists = {}
for variant, table in (("content", "passages"), ("tc", "passages_tc")):
    lists[("bm25", variant)], lists[("dense", variant)] = bm25_lists(variant), dense_lists(table)
    for comp in ("bm25", "dense"):
        save(f"diag_{comp}_{variant}_exp_v1", {q: l[:10] for q, l in lists[(comp, variant)].items()},
             {"system": f"{comp} only (diagnostic)", "text": variant, "expansion": True, "k": 10})
print("component runs written")

score = {}                                                     # --- RRF over the title+content lists
cands = {}
for q in queries:
    s = defaultdict(float)
    for ranked in (lists[("bm25", "tc")][q["qid"]], lists[("dense", "tc")][q["qid"]]):
        for rank, pid in enumerate(ranked, start=1):
            s[pid] += 1.0 / (RRF_K + rank)
    cands[q["qid"]] = sorted(s, key=s.get, reverse=True)[:DEPTH]
base_cfg = {"system": "hybrid_rrf", "text": "title + content (with_title)", "bm25": "bm25s k1=1.5 b=0.75 english stopwords",
            "dense": "BAAI/bge-small-en-v1.5 pgvector passages_tc", "depth_each": DEPTH, "rrf_k": RRF_K,
            "expansion": True, "k": 10}
save("hybrid_rrf_v1_tc_v1", {q: l[:10] for q, l in cands.items()}, base_cfg)
save("hybrid_rrf_v1_tc_v1_top100", cands, base_cfg)

reranker = CrossEncoder("BAAI/bge-reranker-base", device="cuda", max_length=512)   # --- rerank on title + content
t0, run = time.time(), {}
for q in queries:
    pids = cands[q["qid"]]
    sc = reranker.predict([(q["query"], text["tc"][p]) for p in pids], batch_size=32, show_progress_bar=False)
    run[q["qid"]] = [p for p, _ in sorted(zip(pids, sc), key=lambda x: x[1], reverse=True)[:10]]
save("hybrid_rrf_rerank_bge_base_v1_tc_v1", run,
     {"system": "hybrid_rrf + rerank", "text": "title + content (with_title)", "candidates": "hybrid_rrf_v1_tc_v1_top100.json",
      "reranker": "BAAI/bge-reranker-base", "rerank_depth": DEPTH, "max_length": 512, "expansion": True, "k": 10,
      "rerank_seconds_total": round(time.time() - t0, 1)})
print("wrote evals/runs/hybrid_rrf_rerank_bge_base_v1_tc_v1.json")
