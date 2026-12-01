"""BM25-only baseline over UK-StatuteCorpus -> evals/runs/bm25_v1.json (Day 4)."""
import gzip, json, time, zipfile
from pathlib import Path

import bm25s

ZIP = Path("data/external/uk-statutecorpus_v1.0.zip")
CORPUS = "uk-statutecorpus_v1.0/corpus/uk-statutecorpus_passages_2020-2024_v1.0.jsonl.gz"
GOLD = Path("data/gold/eval100/uk-statutecorpus_eval100_2020-2024_v1.0.jsonl")
OUT = Path("evals/runs/bm25_v1.json")
CONFIG = {"system": "bm25", "library": f"bm25s {bm25s.__version__}", "k1": 1.5, "b": 0.75,
          "text": "content", "stopwords": "english", "stemmer": None, "k": 10}

t0 = time.time()
ids, texts = [], []
with zipfile.ZipFile(ZIP) as z, z.open(CORPUS) as raw:
    for line in gzip.open(raw, "rt", encoding="utf-8"):
        p = json.loads(line)
        ids.append(p["metadata"]["chunk_id"])
        texts.append(p["content"])
print(f"loaded {len(ids):,} passages in {time.time() - t0:.0f}s")

retriever = bm25s.BM25(k1=CONFIG["k1"], b=CONFIG["b"])
retriever.index(bm25s.tokenize(texts, stopwords=CONFIG["stopwords"]))
print(f"indexed in {time.time() - t0:.0f}s total")

queries = [json.loads(line) for line in GOLD.open(encoding="utf-8")]
q_tokens = bm25s.tokenize([q["query"] for q in queries], stopwords=CONFIG["stopwords"])
doc_idx, _scores = retriever.retrieve(q_tokens, k=CONFIG["k"])

run = {q["qid"]: [ids[i] for i in row] for q, row in zip(queries, doc_idx.tolist())}
OUT.parent.mkdir(parents=True, exist_ok=True)
OUT.write_text(json.dumps({"config": CONFIG, "run": run}, indent=1))
print(f"wrote {OUT} ({len(run)} queries) in {time.time() - t0:.0f}s")