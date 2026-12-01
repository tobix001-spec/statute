"""Whole-dataset facts about Eval100 + corpus, to document before writing the harness."""
import ast, gzip, json, zipfile
from collections import Counter
from pathlib import Path

GOLD = Path("data/gold/eval100/uk-statutecorpus_eval100_2020-2024_v1.0.jsonl")
ZIP = Path("data/external/uk-statutecorpus_v1.0.zip")
CORPUS = "uk-statutecorpus_v1.0/corpus/uk-statutecorpus_passages_2020-2024_v1.0.jsonl.gz"

queries = [json.loads(line) for line in GOLD.open(encoding="utf-8")]
gold_ids = {a["chunk_id"] for q in queries for a in q["answers"]}
print("queries:", len(queries), "| judged passages:", len(gold_ids))
print("legislation types:", Counter(q["legislation_type"] for q in queries).most_common())
print("rel pattern per query:", Counter(tuple(sorted(a["rel"] for a in q["answers"])) for q in queries))
print("answers from the query's own doc:", sum(a["chunk_id"].startswith(q["doc_id"] + "#") for q in queries for a in q["answers"]), "/ 300")
print("query length (words): min", min(len(q["query"].split()) for q in queries), "max", max(len(q["query"].split()) for q in queries))

meta_keys, url_tails, found, n = Counter(), Counter(), 0, 0
with zipfile.ZipFile(ZIP) as z, z.open(CORPUS) as raw:
    for line in gzip.open(raw, "rt", encoding="utf-8"):
        p = json.loads(line)
        m = ast.literal_eval(p["metadata"]) if isinstance(p["metadata"], str) else p["metadata"]
        n += 1
        meta_keys.update(m.keys())
        url_tails[m.get("source_url", "").rstrip("/").rsplit("/", 1)[-1]] += 1
        found += m.get("chunk_id") in gold_ids
print("\ncorpus passages:", n)
print("metadata fields:", dict(meta_keys))
print("source_url endings (top 8):", url_tails.most_common(8))
print("gold passages found in corpus:", found, "/", len(gold_ids))