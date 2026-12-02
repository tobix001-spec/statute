"""Day 9: inspect data/sft/form_v1.jsonl before training — size, mix, length, leakage (EXPERIMENT_QLORA.md rule 8)."""
import json, random, re, statistics
from pathlib import Path

from statute.retrieve import Retriever

rows = [json.loads(l) for l in Path("data/sft/form_v1.jsonl").open(encoding="utf-8")]
meta = [r["meta"] for r in rows]
n = len(rows)
print(f"examples {n}")
for key in ("repaired", "stripped", "seed_passage_cited"):
    k = sum(bool(m[key]) for m in meta)
    print(f"  {key:<20} {k:>4}  ({k / n:.0%})")

# Length: chars/3 ≈ tokens (same rule as the context guard). Decides max sequence length for training.
total = [sum(len(m["content"]) for m in r["messages"]) // 3 for r in rows]
answer = [len(r["messages"][-1]["content"]) // 3 for r in rows]
print(f"est. tokens per example: median {statistics.median(total):.0f}, max {max(total)}; "
      f"answer median {statistics.median(answer):.0f}, max {max(answer)}")

# Leakage: no Eval100 / curated instrument may appear anywhere in an example — as the seed OR among the
# retrieved context passages. Context passages start with the instrument title, so match on titles.
r = Retriever()
gold_docs = {json.loads(l)["doc_id"] for l in Path("data/gold/eval100/uk-statutecorpus_eval100_2020-2024_v1.0.jsonl").open(encoding="utf-8")}
curated = [json.loads(l) for f in ("data/curated/qa_v1.jsonl", "data/curated/qa_injection_v1.jsonl")
           for l in Path(f).open(encoding="utf-8")]
urls = sorted({u for it in curated for u in it["expected_urls"]})
cur_docs = {d for (d,) in r.db.execute("SELECT doc_id FROM passages WHERE source_url = ANY(%s)", (urls,)).fetchall()}
excluded = gold_docs | cur_docs
titles = {t.splitlines()[0] for (t,) in r.db.execute("SELECT DISTINCT title FROM passages WHERE doc_id = ANY(%s)",
                                                      (sorted(excluded),)).fetchall()}
seed_leaks = sum(m["seed_doc"] in excluded for m in meta)
ctx_leaks = [i for i, row in enumerate(rows)       # messages[-2] = the real user turn (earlier turns are few-shot)
             if any(t in titles for t in re.findall(r"^\[P\d+\] (.+?): ", row["messages"][-2]["content"], re.M))]
print(f"leakage: seeds from excluded instruments {seed_leaks}; examples with an excluded instrument in context {len(ctx_leaks)}")

# Training file: drop context leaks (rule 8, strict reading) and answers that start mid-sentence (bad form).
bad_form = {i for i, row in enumerate(rows) if row["messages"][-1]["content"][:1].islower()}
drop = set(ctx_leaks) | bad_form
TRAIN = Path("data/sft/form_v1_train.jsonl")
with TRAIN.open("w", encoding="utf-8") as f:
    for i, row in enumerate(rows):
        if i not in drop:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
print(f"dropped {len(ctx_leaks)} context leaks + {len(bad_form - set(ctx_leaks))} bad form -> {n - len(drop)} in {TRAIN}")

# Spot-check: 3 random examples (question + final answer) to read by eye.
for row in random.Random(1).sample(rows, 3):
    print("\n" + "=" * 80 + f"\nQ: {row['meta']['question']}\n--- answer ---\n{row['messages'][-1]['content']}")
