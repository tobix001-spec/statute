"""Rerank hybrid top-100 candidates with a cross-encoder -> evals/runs/hybrid_rrf_rerank_bge_base_v1.json"""
import json, os, time
from pathlib import Path

import psycopg
from dotenv import dotenv_values
from sentence_transformers import CrossEncoder

MODEL = "BAAI/bge-reranker-base"
GOLD = Path("data/gold/eval100/uk-statutecorpus_eval100_2020-2024_v1.0.jsonl")
TAG = f"_{os.environ['RUN_TAG']}" if os.environ.get("RUN_TAG") else ""   # Day 12: keep the adopted run files intact
CANDIDATES = Path(f"evals/runs/hybrid_rrf_v1{TAG}_top100.json")
OUT = Path(f"evals/runs/hybrid_rrf_rerank_bge_base_v1{TAG}.json")
CONFIG = {"system": "hybrid_rrf + rerank", "candidates": CANDIDATES.name, "reranker": MODEL,
          "rerank_depth": 100, "max_length": 512, "k": 10}
env = dotenv_values(".env")

queries = {q["qid"]: q["query"] for q in map(json.loads, GOLD.open(encoding="utf-8"))}
cands = json.loads(CANDIDATES.read_text())["run"]
needed = sorted({pid for lst in cands.values() for pid in lst})
with psycopg.connect(host="127.0.0.1", port=env["POSTGRES_PORT"], user=env["POSTGRES_USER"],
                     password=env["POSTGRES_PASSWORD"], dbname=env["POSTGRES_DB"]) as conn:
    text = dict(conn.execute("SELECT chunk_id, content FROM passages WHERE chunk_id = ANY(%s)", (needed,)).fetchall())
print(f"fetched {len(text):,} candidate passages")

model = CrossEncoder(MODEL, device="cuda", max_length=CONFIG["max_length"])
t0, run = time.time(), {}
for qid, pids in cands.items():
    scores = model.predict([(queries[qid], text[p]) for p in pids], batch_size=32)
    ranked = sorted(zip(pids, scores), key=lambda x: x[1], reverse=True)
    run[qid] = [pid for pid, _ in ranked[:10]]
secs = time.time() - t0
CONFIG["rerank_seconds_total"] = round(secs, 1)
print(f"reranked {len(run)} queries x 100 in {secs:.0f}s ({secs / len(run):.2f}s per query)")

OUT.write_text(json.dumps({"config": CONFIG, "run": run}, indent=1))
print("wrote", OUT)