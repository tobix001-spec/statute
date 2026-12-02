"""Statute end to end: retrieve -> answer (check/repair/strip) -> verify cited sources -> cited answer."""
from __future__ import annotations

import re

import httpx

from statute.answer import answer
from statute.checks import DISCLAIMER, LABEL, check_answer
from statute.prompting import ABSTAIN
from statute.retrieve import Retriever
from statute.verify import check_source, format_citation

K, MAX_CHARS = 8, 1500                  # most passages that fit the num_ctx 8192 budget (≈500 tokens each)
CITABLE = {"verified", "text_differs"}  # not_law / editorial / unavailable sources may not support a claim


def _passage_text(p: dict) -> str:
    body = p["content"] if len(p["content"]) <= MAX_CHARS else p["content"][:MAX_CHARS] + " …[passage truncated]"
    return f"{p['title'].splitlines()[0]}: {body}"


def ask_statute(question: str, retriever: Retriever, client: httpx.Client) -> dict:
    passages = retriever.search(question, k=K)
    ans = answer(question, [_passage_text(p) for p in passages])
    text = ans["answer"]
    cited = sorted({int(n) for g in LABEL.findall(text) for n in re.findall(r"P(\d+)", g) if 1 <= int(n) <= len(passages)})
    checks = {n: check_source(passages[n - 1], client) for n in cited}

    kept = []
    for line in text.splitlines():
        labels = {int(n) for g in LABEL.findall(line) for n in re.findall(r"P(\d+)", g)}
        if labels and not any(checks.get(n, {}).get("status") in CITABLE for n in labels):
            continue                                        # every source behind this line is unusable
        kept.append(line)
    body = [l for l in kept if l.strip() and l.strip() != DISCLAIMER]
    if not any(LABEL.search(l) for l in body) and not (body and body[0].startswith(ABSTAIN)):
        body = [ABSTAIN]

    used = sorted({int(n) for l in body for g in LABEL.findall(l) for n in re.findall(r"P(\d+)", g)})
    renumber = {old: new for new, old in enumerate(used, start=1)}
    final = "\n".join(body)
    for old, new in renumber.items():
        final = re.sub(rf"\bP{old}\b", f"#{new}", final)
    final = final.replace("#", "")
    sources = [f"[{renumber[n]}] {format_citation(passages[n - 1], checks[n])}"
               + ("  ⚠ live text differs from the indexed copy — check the source" if checks[n]["status"] == "text_differs" else "")
               for n in used]
    return {"question": question, "answer": "\n".join([final, "", "Sources:", *sources, "", DISCLAIMER]) if used
            else f"{ABSTAIN}\n\n{DISCLAIMER}",
            "passages": [p["chunk_id"] for p in passages], "source_checks": checks, "repaired": ans["repaired"],
            "stripped": ans["stripped"], "seconds": ans["seconds"], "final_checks": check_answer(final, len(used) or 1)}