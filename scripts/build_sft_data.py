"""Day 9: build synthetic fine-tuning data for answer FORM (see docs/EXPERIMENT_QLORA.md).

passages from instruments outside Eval100 and the curated set -> base model writes a question (qgen_v1)
-> full Statute pipeline -> keep only clean, checked answers -> chat-format training examples.
"""
import json, os, random, time
from pathlib import Path

import httpx

from statute.pipeline import ask_statute
from statute.prompting import PROMPTS, ask, build_messages
from statute.quality import classify
from statute.retrieve import Retriever

N_PASSAGES = int(os.environ.get("N_PASSAGES", 400))       # set N_PASSAGES=3 for a quick smoke test
OUT = Path("data/sft/form_v1.jsonl")
PARTIAL = OUT.with_suffix(".partial.jsonl")       # written as we go; renamed only when the run finishes

gold = [json.loads(l) for l in Path("data/gold/eval100/uk-statutecorpus_eval100_2020-2024_v1.0.jsonl").open(encoding="utf-8")]
curated = [json.loads(l) for f in ("data/curated/qa_v1.jsonl", "data/curated/qa_injection_v1.jsonl")
           for l in Path(f).open(encoding="utf-8")]
r = Retriever()
curated_docs = {d for (d,) in r.db.execute("SELECT doc_id FROM passages WHERE source_url = ANY(%s)",
                                            (sorted({u for it in curated for u in it["expected_urls"]}),)).fetchall()}
excluded = {q["doc_id"] for q in gold} | curated_docs          # rule 8: no leakage into the 63 test questions

rows = r.db.execute("SELECT chunk_id, doc_id, title, source_url, content FROM passages "
                    "WHERE token_count BETWEEN 80 AND 450 ORDER BY chunk_id").fetchall()
pool = [x for x in rows if x[1] not in excluded and classify(x[3], x[4]) == {"kind": "law", "why": None, "prospective": False}]
rng, picked, seen_docs = random.Random(9), [], set()
for x in rng.sample(pool, len(pool)):
    if x[1] not in seen_docs:
        picked.append(x)
        seen_docs.add(x[1])
    if len(picked) == N_PASSAGES:
        break
print(f"pool {len(pool):,} passages from allowed instruments; picked {len(picked)} (one per instrument)")

qgen = (PROMPTS / "qgen_v1.md").read_text(encoding="utf-8")
client = httpx.Client(headers={"User-Agent": "statute-research-client/0.1"}, timeout=120, follow_redirects=True)
OUT.parent.mkdir(parents=True, exist_ok=True)
# Resume: `picked` is the same every run (seed 9), so restart just after the last seed already kept in PARTIAL.
done = [json.loads(l)["meta"]["seed_chunk"] for l in PARTIAL.open(encoding="utf-8")] if PARTIAL.exists() else []
order = {x[0]: i for i, x in enumerate(picked, start=1)}
start = max((order[c] for c in done), default=0) + 1
kept, t0 = len(done), time.time()
if done:
    print(f"resuming: {len(done)} examples already in {PARTIAL.name}, starting at passage {start}")
with PARTIAL.open("a", encoding="utf-8") as f:
    for i, (chunk_id, doc_id, title, url, content) in enumerate(picked, start=1):
        if i < start:
            continue
        q = ask([{"role": "system", "content": qgen},
                 {"role": "user", "content": f"<passage>\n{title.splitlines()[0]}: {content[:1500]}\n</passage>"}],
                max_answer=80)["answer"].strip().splitlines()[0].strip()
        try:
            res = ask_statute(q, r, client)
        except ValueError:                                     # context guard refused: skip this one
            continue
        fc = res["final_checks"]
        cited_ids = {res["passages"][int(n) - 1] for n in res["source_checks"]}
        cited_docs = {cid.split("#")[0] for cid in cited_ids}
        # Grounding filter (Day 9): the question was written FROM the seed passage, so a correct answer must cite
        # the seed's instrument. Smoke-test example 2 drifted to another instrument and invented an Act name.
        clean = (not fc.get("abstained") and not fc.get("uncited_sentences") and not res.get("unsupported")
                 and not res["injection"]["question"] and not res["injection"]["passages"] and res["source_checks"]
                 and doc_id in cited_docs)
        if clean:
            messages = build_messages(res["clean_question"], res["passage_texts"])
            f.write(json.dumps({"messages": messages + [{"role": "assistant", "content": res["answer_p_labels"]}],
                                "meta": {"seed_chunk": chunk_id, "seed_doc": doc_id, "question": q,
                                         "seed_passage_cited": chunk_id in cited_ids,
                                         "repaired": res["repaired"], "stripped": bool(res["stripped"])}},
                               ensure_ascii=False) + "\n")
            kept += 1
        if i % 20 == 0:
            print(f"{i}/{len(picked)} done, {kept} kept, {(time.time() - t0) / 60:.0f} min")
PARTIAL.replace(OUT)
print(f"wrote {kept} training examples to {OUT}")
