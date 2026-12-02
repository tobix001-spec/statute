"""Regression check: the Retriever class must reproduce the adopted Day 6 run (nDCG@10 0.3950)."""
import json, time
from pathlib import Path

from run_eval100 import load_gold, score
from statute.retrieve import Retriever

t0 = time.time()
r = Retriever()
print(f"loaded in {time.time() - t0:.0f}s")
queries = [json.loads(line) for line in Path("data/gold/eval100/uk-statutecorpus_eval100_2020-2024_v1.0.jsonl").open(encoding="utf-8")]
t0 = time.time()
run = {q["qid"]: [p["chunk_id"] for p in r.search(q["query"], k=10)] for q in queries}
print(f"100 searches in {time.time() - t0:.0f}s")
print({k: round(v, 4) for k, v in score(run, load_gold()).items()})