"""Score a retrieval run on Eval100. Usage:
    python evals/run_eval100.py --dummy oracle|reversed|wrong
    python evals/run_eval100.py --run evals/runs/<name>.json      (from Day 4)
A run file is JSON: {"Q0001": ["chunk_id_1", ..., "chunk_id_10"], ...}
"""
import argparse, json, statistics
from pathlib import Path

from ranx import Qrels, Run, evaluate

from statute.metrics import ndcg_at_k, recall_at_k, rr_at_k

GOLD = Path("data/gold/eval100/uk-statutecorpus_eval100_2020-2024_v1.0.jsonl")


def load_gold() -> dict[str, dict[str, int]]:
    rows = [json.loads(line) for line in GOLD.open(encoding="utf-8")]
    return {q["qid"]: {a["chunk_id"]: a["rel"] for a in q["answers"]} for q in rows}


def dummy_run(kind: str, gold: dict) -> dict[str, list[str]]:
    qids = sorted(gold)
    if kind == "oracle":
        return {q: sorted(gold[q], key=gold[q].get, reverse=True) for q in qids}
    if kind == "reversed":
        return {q: sorted(gold[q], key=gold[q].get) for q in qids}
    if kind == "wrong":   # each query gets the NEXT query's answers
        return {q: list(gold[qids[(i + 1) % len(qids)]]) for i, q in enumerate(qids)}
    raise ValueError(kind)


def score(run: dict[str, list[str]], gold: dict) -> dict[str, float]:
    per_query = {q: (ndcg_at_k(run.get(q, []), g), rr_at_k(run.get(q, []), g),
                     rr_at_k(run.get(q, []), g, min_rel=3), recall_at_k(run.get(q, []), g)) for q, g in gold.items()}
    names = ["nDCG@10", "MRR@10", "MRR@10(rel=3)", "Recall@10"]
    return {n: statistics.mean(v[i] for v in per_query.values()) for i, n in enumerate(names)}


def ranx_check(run: dict[str, list[str]], gold: dict) -> dict[str, float]:
    scored = {q: {pid: 10.0 - r for r, pid in enumerate(run.get(q, [])[:10])} or {"__none__": 0.0} for q in gold}
    return evaluate(Qrels(gold), Run(scored), ["ndcg@10", "mrr@10", "recall@10"])


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--dummy", choices=["oracle", "reversed", "wrong"])
    g.add_argument("--run", type=Path)
    args = ap.parse_args()

    gold = load_gold()
    run = dummy_run(args.dummy, gold) if args.dummy else json.loads(args.run.read_text())["run"]
    ours, theirs = score(run, gold), ranx_check(run, gold)
    print(f"Run: {args.dummy or args.run}   queries: {len(gold)}")
    for name, value in ours.items():
        print(f"  {name:<14} {value:.4f}")
    for ours_name, ranx_name in [("nDCG@10", "ndcg@10"), ("MRR@10", "mrr@10"), ("Recall@10", "recall@10")]:
        same = abs(ours[ours_name] - theirs[ranx_name]) < 1e-4
        print(f"  ranx {ranx_name:<10} {theirs[ranx_name]:.4f}  {'matches' if same else 'MISMATCH'}")