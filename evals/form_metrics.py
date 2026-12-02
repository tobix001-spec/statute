"""Form metrics on the model's FIRST answer (before repair/strip). Day 9 baseline and fine-tune comparison.
Usage: python evals/form_metrics.py evals/answers/day7_pipeline.jsonl evals/answers/day7_fresh_pipeline.jsonl ...
"""
import json, re, sys
from pathlib import Path

from statute.checks import LABEL, check_answer, split_sentences
from statute.prompting import ABSTAIN


def first_answer(row: dict) -> str | None:
    res = row.get("result", row)                      # curated rows nest the pipeline result under "result"
    return res.get("raw_answer")


def metrics(answers: list[str]) -> dict:
    n = len(answers)
    claims = [check_answer(a, 8) for a in answers]
    no_labels = sum(1 for a in answers if not LABEL.search(a) and not a.strip().startswith(ABSTAIN))
    sentences = [s for a in answers for line in a.splitlines() for s in split_sentences(line)
                 if LABEL.search(s)]
    labels_per = [len(re.findall(r"P\d+", s)) for s in sentences]
    return {
        "answers": n,
        "with_any_uncited_sentence": sum(1 for c in claims if c["uncited_sentences"]) / n,
        "with_no_citation_at_all": no_labels / n,
        "abstained_first_try": sum(1 for a in answers if a.strip().startswith(ABSTAIN)) / n,
        "avg_labels_per_cited_sentence": sum(labels_per) / max(1, len(labels_per)),
        "has_disclaimer": sum(1 for c in claims if c["has_disclaimer"]) / n,
    }


if __name__ == "__main__":
    rows = [json.loads(l) for f in sys.argv[1:] for l in Path(f).open(encoding="utf-8")]
    answers = [a for a in map(first_answer, rows) if a]
    secs = sorted(s for r in rows if (s := r.get("result", r).get("seconds")) is not None)   # model time incl. repair
    out = metrics(answers) | {"median_model_seconds": secs[len(secs) // 2] if secs else None}
    for k, v in out.items():
        rate = isinstance(v, float) and k not in ("avg_labels_per_cited_sentence", "median_model_seconds")
        print(f"  {k:<32} {v:.1%}" if rate else f"  {k:<32} {v:.2f}" if isinstance(v, float) else f"  {k:<32} {v}")