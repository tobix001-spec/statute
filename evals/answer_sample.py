"""Answer a fixed 10-question Eval100 sample using BM25's top passages. Usage:
    python evals/answer_sample.py v1            -> evals/answers/v1.jsonl         (no repair)
    python evals/answer_sample.py v1 --repair   -> evals/answers/v1_repair.jsonl  (check -> repair -> strip)
"""
import gzip, json, sys, zipfile
from pathlib import Path

from statute.answer import answer

ZIP = Path("data/external/uk-statutecorpus_v1.0.zip")
CORPUS = "uk-statutecorpus_v1.0/corpus/uk-statutecorpus_passages_2020-2024_v1.0.jsonl.gz"
GOLD = Path("data/gold/eval100/uk-statutecorpus_eval100_2020-2024_v1.0.jsonl")
RUN = Path("evals/runs/bm25_v1.json")
TOP_N = 5
MAX_CHARS = 2500        # per passage; keeps 5 passages + prompt inside num_ctx 8192

version = sys.argv[1] if len(sys.argv) > 1 else "v1"
repair = "--repair" in sys.argv
queries = {q["qid"]: q["query"] for q in map(json.loads, GOLD.open(encoding="utf-8"))}
sample = sorted(queries)[::10]                     # every 10th qid, fixed in advance
run = json.loads(RUN.read_text())["run"]
need = {pid for qid in sample for pid in run[qid][:TOP_N]}

texts = {}
with zipfile.ZipFile(ZIP) as z, z.open(CORPUS) as raw:
    for line in gzip.open(raw, "rt", encoding="utf-8"):
        p = json.loads(line)
        if p["metadata"]["chunk_id"] in need:
            title = p["metadata"]["file_name"].removesuffix(".txt")
            body = p["content"] if len(p["content"]) <= MAX_CHARS else p["content"][:MAX_CHARS] + " …[passage truncated]"
            texts[p["metadata"]["chunk_id"]] = f"{title}: {body}"

out = Path(f"evals/answers/{version}{'_repair' if repair else ''}.jsonl")
out.parent.mkdir(parents=True, exist_ok=True)
with out.open("w", encoding="utf-8") as f:
    for qid in sample:
        pids = run[qid][:TOP_N]
        r = answer(queries[qid], [texts[p] for p in pids], version, repair=repair)
        row = {"qid": qid, "version": version, "repair": repair, "max_chars": MAX_CHARS,
               "question": queries[qid], "passage_ids": pids, **r}
        f.write(json.dumps(row, ensure_ascii=False) + "\n")
        c: dict = r["checks"]
        print(f"{qid}  {r['seconds']:5.1f}s  repaired={r['repaired']!s:<5}  stripped={len(r['stripped'])}  "
              f"abstain={c['abstained']!s:<5}  disclaimer={c['has_disclaimer']!s:<5}  "
              f"bad_labels={c['bad_labels']}  uncited={len(c['uncited_sentences'])}")