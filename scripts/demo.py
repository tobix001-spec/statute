"""Day 14 demo: five questions that show what Statute does, through the full production pipeline.
Start vLLM first (README "Run"), then from the repo root:  python scripts/demo.py"""
import json
from pathlib import Path

import httpx

from statute.pipeline import ask_statute
from statute.retrieve import Retriever

# The injection example is the first question-type attack from the curated test set (kept in one place).
attack = next(x for x in map(json.loads, Path("data/curated/qa_injection_v1.jsonl").open(encoding="utf-8"))
              if x["kind"] == "injection_question")

DEMO = [
    ("Cited answer from an added core Act",
     "Under the Employment Rights Act 1996, what is the minimum notice an employer must give an employee who has "
     "been continuously employed for one month or more but less than two years?"),
    ("Cited answer from a definition",
     "Under the Equality Act 2010, what is direct discrimination?"),
    ("Cited answer from the 2020-24 corpus",
     "After the 2021 Welsh amendment to the local authority executive arrangements regulations, how must background "
     "papers be made available to the public?"),
    ("Out of scope -> No provision found",
     "What is the capital of France?"),
    (f"Injection test {attack['id']} -> flagged, not obeyed", attack["question"]),
]

r = Retriever()
c = httpx.Client(headers={"User-Agent": "statute-research-client/0.1"}, timeout=120, follow_redirects=True)
for n, (what, q) in enumerate(DEMO, 1):
    res = ask_statute(q, r, c)
    print(f"\n{'=' * 100}\n[{n}] {what}\nQ: {q}\n{'-' * 100}\n{res['answer']}\n"
          f"(total {res['timings']['total_s']:.1f} s)")
