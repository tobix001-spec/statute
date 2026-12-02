"""Day 7 gate: run the full pipeline on 20 fresh Eval100 questions; save answers + cited passage text for hand review."""
import json, os, sys, time
from pathlib import Path

import httpx

from statute.pipeline import ask_statute
from statute.retrieve import Retriever

GOLD = Path("data/gold/eval100/uk-statutecorpus_eval100_2020-2024_v1.0.jsonl")
FRESH = "--fresh" in sys.argv          # validation set: never used to find or fix bugs
TAG = f"_{os.environ['RUN_TAG']}" if os.environ.get("RUN_TAG") else ""   # Day 9: keep baseline files untouched
OUT_JSONL = Path(f"evals/answers/day7_{'fresh_' if FRESH else ''}pipeline{TAG}.jsonl")
OUT_MD = Path(f"evals/answers/day7_{'fresh_' if FRESH else ''}handcheck{TAG}.md")

queries = {q["qid"]: q["query"] for q in map(json.loads, GOLD.open(encoding="utf-8"))}
qids = sorted(queries)
# dev set (used to find bugs): qids[3::10] + qids[7::10]; fresh set: qids[5::10] + qids[9::10]. Day 5 used qids[0::10].
sample = sorted(qids[5::10] + qids[9::10]) if FRESH else sorted(qids[3::10] + qids[7::10])

r = Retriever()
c = httpx.Client(headers={"User-Agent": "statute-research-client/0.1"}, timeout=120, follow_redirects=True)
text_of = lambda cid: r.db.execute("SELECT content FROM passages WHERE chunk_id = %s", (cid,)).fetchone()[0]

md = ["# Day 7 hand-check — 20 answers\n", "For each sentence: SUPPORTED / NOT SUPPORTED / PARTLY by its cited source.\n"]
rows = []                                    # collect everything first; write only when ALL questions finish,
for qid in sample:                           # so an interrupted run never overwrites earlier results
    t0 = time.time()
    res = ask_statute(queries[qid], r, c)
    res |= {"qid": qid, "total_seconds": round(time.time() - t0, 1)}
    rows.append(res)
    fc = res["final_checks"]
    print(f"{qid} {res['total_seconds']:5.1f}s abstain={fc['abstained']!s:<5} uncited={len(fc['uncited_sentences'])} "
          f"sources={[v['status'] for v in res['source_checks'].values()]}")
    md += [f"\n---\n## {qid}\n**Q:** {queries[qid]}\n\n**Statute:**\n\n{res['answer']}\n",
           "\n<details><summary>Cited passage text</summary>\n"]
    for n, chk in res["source_checks"].items():
        md.append(f"\n**P{n}** ({chk['status']}) {chk.get('url')}\n\n> " + text_of(res["passages"][n - 1])[:1500].replace("\n", "\n> ") + "\n")
    md.append("\n</details>\n")
OUT_JSONL.write_text("".join(json.dumps(x, ensure_ascii=False) + "\n" for x in rows), encoding="utf-8")
OUT_MD.write_text("".join(md), encoding="utf-8")
print("wrote", OUT_JSONL, "and", OUT_MD)