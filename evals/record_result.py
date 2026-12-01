"""Score a run file and append one row to evals/RESULTS.md. Usage:
    python evals/record_result.py evals/runs/bm25_v1.json "BM25 baseline"
"""
import json, subprocess, sys
from datetime import date
from pathlib import Path
from run_eval100 import load_gold, score

RESULTS = Path("evals/RESULTS.md")
HEADER = """# Eval100 results

Every run is appended by `evals/record_result.py`. Never edit rows by hand.
Metrics are defined in `docs/EVAL100.md`. Baseline = first row.

| Date | Git | Run | Label | nDCG@10 | MRR@10 | MRR@10 (rel=3) | Recall@10 | Config |
|---|---|---|---|---|---|---|---|---|
"""


def git_hash() -> str:
    h = subprocess.run(["git", "rev-parse", "--short", "HEAD"], capture_output=True, text=True).stdout.strip()
    dirty = subprocess.run(["git", "status", "--porcelain", "--", "src", "evals"], capture_output=True, text=True).stdout.strip()
    return h + ("-dirty" if dirty else "")


if __name__ == "__main__":
    if len(sys.argv) != 3:    
        print(__doc__    )
        sys.exit(2)
    run_path, label = Path(sys.argv[1]), sys.argv[2]
    data = json.loads(run_path.read_text())
    m = score(data["run"], load_gold())
    cfg = json.dumps(data["config"], separators=(",", ":"))
    row = (f"| {date.today()} | `{git_hash()}` | `{run_path.as_posix()}` | {label} | {m['nDCG@10']:.4f} | "
           f"{m['MRR@10']:.4f} | {m['MRR@10(rel=3)']:.4f} | {m['Recall@10']:.4f} | `{cfg}` |\n")
    if not RESULTS.exists():
        RESULTS.write_text(HEADER, encoding="utf-8")
    with RESULTS.open("a", encoding="utf-8") as f:
        f.write(row)
    print(row)