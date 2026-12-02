"""Pick 12 random citable passages from instruments Eval100 never asks about -> data/curated/candidates.jsonl"""
import json, random
from pathlib import Path

import psycopg
from dotenv import dotenv_values

from statute.quality import classify

env = dotenv_values(".env")
gold = [json.loads(l) for l in Path("data/gold/eval100/uk-statutecorpus_eval100_2020-2024_v1.0.jsonl").open(encoding="utf-8")]
eval_docs = {q["doc_id"] for q in gold}                      # avoid every instrument Eval100 uses

with psycopg.connect(host="127.0.0.1", port=env["POSTGRES_PORT"], user=env["POSTGRES_USER"],
                     password=env["POSTGRES_PASSWORD"], dbname=env["POSTGRES_DB"]) as conn:
    rows = conn.execute("SELECT chunk_id, doc_id, title, source_url, content FROM passages "
                        "WHERE token_count BETWEEN 120 AND 400 ORDER BY chunk_id").fetchall()

pool = [r for r in rows if r[1] not in eval_docs and classify(r[3], r[4])["kind"] == "law"
        and not classify(r[3], r[4])["prospective"]]
rng, picked, used_docs = random.Random(2026), [], set()
for r in rng.sample(pool, len(pool)):
    if r[1] not in used_docs:                                # one passage per instrument -> variety
        picked.append(r)
        used_docs.add(r[1])
    if len(picked) == 12:
        break

out = Path("data/curated/candidates.jsonl")
out.parent.mkdir(parents=True, exist_ok=True)
out.write_text("".join(json.dumps({"chunk_id": c, "title": t.splitlines()[0], "url": u, "content": x},
                                  ensure_ascii=False) + "\n" for c, _, t, u, x in picked), encoding="utf-8")
print(f"pool: {len(pool):,} eligible passages; wrote {len(picked)} to {out}")
for c, _, t, u, x in picked:
    print(f"- {t.splitlines()[0][:80]} | {u[-45:]}")