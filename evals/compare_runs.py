"""Paired significance test between two runs on Eval100. Usage:
    python evals/compare_runs.py evals/runs/bm25_v1.json evals/runs/dense_bge_small_v1.json
"""
import json, sys
from pathlib import Path

from ranx import Qrels, Run, compare

from run_eval100 import load_gold
from statute.metrics import ndcg_at_k


def as_ranx(run: dict, gold: dict, name: str) -> Run:
    scored = {q: {pid: 10.0 - r for r, pid in enumerate(run.get(q, [])[:10])} or {"__none__": 0.0} for q in gold}
    return Run(scored, name=name)


if __name__ == "__main__":
    if len(sys.argv) != 3:
        print(__doc__)
        sys.exit(2)
    gold = load_gold()
    paths = [Path(a) for a in sys.argv[1:]]
    runs = [json.loads(p.read_text())["run"] for p in paths]

    a, b = ([ndcg_at_k(r.get(q, []), g) for q, g in gold.items()] for r in runs)
    wins = sum(y > x for x, y in zip(a, b))
    losses = sum(y < x for x, y in zip(a, b))
    print(f"per-query nDCG@10: {paths[1].stem} better on {wins}, worse on {losses}, tied on {len(a) - wins - losses}")

    report = compare(qrels=Qrels(gold), runs=[as_ranx(r, gold, p.stem) for r, p in zip(runs, paths)],
                     metrics=["ndcg@10", "mrr@10", "recall@10"], stat_test="fisher", max_p=0.05)
    print(report)