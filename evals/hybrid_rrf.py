"""Hybrid retrieval: BM25 top-100 + dense top-100 fused with RRF (k=60) -> top-10 run + top-100 candidates."""
import gzip, json, zipfile
from collections import defaultdict
from pathlib import Path

import bm25s
import psycopg
from dotenv import dotenv_values
from pgvector.psycopg import register_vector
from sentence_transformers import SentenceTransformer

ZIP = Path("data/external/uk-statutecorpus_v1.0.zip")
CORPUS = "uk-statutecorpus_v1.0/corpus/uk-statutecorpus_passages_2020-2024_v1.0.jsonl.gz"
GOLD = Path("data/gold/eval100/uk-statutecorpus_eval100_2020-2024_v1.0.jsonl")
DEPTH, RRF_K = 100, 60
CONFIG = {"system": "hybrid_rrf", "bm25": "bm25s k1=1.5 b=0.75 english stopwords", "dense": "BAAI/bge-small-en-v1.5 pgvector",
          "depth_each": DEPTH, "rrf_k": RRF_K, "k": 10}
env = dotenv_values(".env")
queries = [json.loads(line) for line in GOLD.open(encoding="utf-8")]

ids, texts = [], []                                            # --- BM25 top-100 (same settings as Day 4)
with zipfile.ZipFile(ZIP) as z, z.open(CORPUS) as raw:
    for line in gzip.open(raw, "rt", encoding="utf-8"):
        p = json.loads(line)
        ids.append(p["metadata"]["chunk_id"])
        texts.append(p["content"])
bm25 = bm25s.BM25(k1=1.5, b=0.75)
bm25.index(bm25s.tokenize(texts, stopwords="english"))
idx, _ = bm25.retrieve(bm25s.tokenize([q["query"] for q in queries], stopwords="english"), k=DEPTH)
bm25_lists = {q["qid"]: [ids[i] for i in row] for q, row in zip(queries, idx.tolist())}

model = SentenceTransformer("BAAI/bge-small-en-v1.5", device="cuda")   # --- dense top-100
qvecs = model.encode(["Represent this sentence for searching relevant passages: " + q["query"] for q in queries],
                     normalize_embeddings=True)
dense_lists = {}
with psycopg.connect(host="127.0.0.1", port=env["POSTGRES_PORT"], user=env["POSTGRES_USER"],
                     password=env["POSTGRES_PASSWORD"], dbname=env["POSTGRES_DB"]) as conn:
    register_vector(conn)
    conn.execute("SET hnsw.ef_search = 200")
    for q, v in zip(queries, qvecs):
        rows = conn.execute("SELECT chunk_id FROM passages ORDER BY embedding <=> %s LIMIT %s", (v, DEPTH)).fetchall()
        dense_lists[q["qid"]] = [r[0] for r in rows]

candidates, run = {}, {}                                       # --- Reciprocal Rank Fusion
for q in queries:
    score = defaultdict(float)
    for ranked in (bm25_lists[q["qid"]], dense_lists[q["qid"]]):
        for rank, pid in enumerate(ranked, start=1):
            score[pid] += 1.0 / (RRF_K + rank)
    fused = sorted(score, key=score.get, reverse=True)
    candidates[q["qid"]], run[q["qid"]] = fused[:DEPTH], fused[:10]

Path("evals/runs/hybrid_rrf_v1.json").write_text(json.dumps({"config": CONFIG, "run": run}, indent=1))
Path("evals/runs/hybrid_rrf_v1_top100.json").write_text(json.dumps({"config": CONFIG, "run": candidates}))
print("wrote evals/runs/hybrid_rrf_v1.json (top-10) and hybrid_rrf_v1_top100.json (candidates for reranking)")