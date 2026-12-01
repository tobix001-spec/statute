"""Vector-only retrieval (bge-small + pgvector HNSW) on Eval100 -> evals/runs/dense_bge_small_v1.json"""
import json, time
from pathlib import Path

import psycopg
from dotenv import dotenv_values
from pgvector.psycopg import register_vector
from sentence_transformers import SentenceTransformer

MODEL = "BAAI/bge-small-en-v1.5"
QUERY_PREFIX = "Represent this sentence for searching relevant passages: "
GOLD = Path("data/gold/eval100/uk-statutecorpus_eval100_2020-2024_v1.0.jsonl")
OUT = Path("evals/runs/dense_bge_small_v1.json")
CONFIG = {"system": "dense", "model": MODEL, "query_prefix": True, "store": "pgvector hnsw cosine",
          "hnsw_ef_search": 100, "passage_max_tokens": 512, "k": 10}
env = dotenv_values(".env")

queries = [json.loads(line) for line in GOLD.open(encoding="utf-8")]
model = SentenceTransformer(MODEL, device="cuda")
qvecs = model.encode([QUERY_PREFIX + q["query"] for q in queries], normalize_embeddings=True)

t0 = time.time()
run = {}
with psycopg.connect(host="127.0.0.1", port=env["POSTGRES_PORT"], user=env["POSTGRES_USER"],
                     password=env["POSTGRES_PASSWORD"], dbname=env["POSTGRES_DB"]) as conn:
    register_vector(conn)
    conn.execute(f"SET hnsw.ef_search = {CONFIG['hnsw_ef_search']}")
    for q, v in zip(queries, qvecs):
        rows = conn.execute("SELECT chunk_id FROM passages ORDER BY embedding <=> %s LIMIT %s",
                            (v, CONFIG["k"])).fetchall()
        run[q["qid"]] = [r[0] for r in rows]
print(f"searched {len(run)} queries in {time.time() - t0:.1f}s")

OUT.write_text(json.dumps({"config": CONFIG, "run": run}, indent=1))
print("wrote", OUT)