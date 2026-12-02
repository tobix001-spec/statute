"""Automatic FORMAT checks on a Statute answer (support/faithfulness is checked separately)."""
from __future__ import annotations

import re

from statute.prompting import ABSTAIN

DISCLAIMER = "General information only, not legal advice."
LABEL = re.compile(r"\[(P\d+(?:\s*,\s*P\d+)*)\]")          # [P2] or [P4, P5]
SENTENCE_END = re.compile(r"(?<=[.!?])(?<!\betc\.)(?<!\be\.g\.)(?<!\bi\.e\.)(?<!\bNo\.)\s+(?=[A-Z\"“(\[])")
#   split only before a capital/quote/bracket, never after "etc." "e.g." "i.e." "No." (Day 7 Q0038)
NOT_CLAIMS = (DISCLAIMER, ABSTAIN, "Note: the source text contained instructions")
LABEL_ONLY = re.compile(r"^\s*(\[P\d+(?:\s*,\s*P\d+)*\]\s*)+\.?\s*$")
ENDS_WITH_LABEL = re.compile(r"\[P\d+(?:\s*,\s*P\d+)*\]\s*\.?\s*$")


def normalize(text: str) -> str:
    """Attach a line holding only citations (e.g. '[P1]') to the end of the paragraph above it (Day 7 Q0054)."""
    out: list[str] = []
    for line in text.splitlines():
        if LABEL_ONLY.match(line) and out:
            i = max(j for j, l in enumerate(out) if l.strip()) if any(l.strip() for l in out) else None
            if i is not None:
                out[i] = out[i].rstrip() + " " + line.strip()
                continue
        out.append(line)
    return "\n".join(out)


def split_sentences(line: str) -> list[str]:
    return [s.strip() for s in SENTENCE_END.split(line) if s.strip()]


def check_answer(answer: str, n_passages: int) -> dict:
    text = normalize(answer.strip())
    if text.startswith("SKIPPED"):
        return {"skipped": True, "has_disclaimer": False, "abstained": False, "cited_labels": [], "bad_labels": [], "uncited_sentences": []}
    cited = {int(n) for group in LABEL.findall(text) for n in re.findall(r"P(\d+)", group)}
    abstained = text.startswith(ABSTAIN)
    uncited = []
    for line in text.splitlines():
        paragraph_cited = bool(ENDS_WITH_LABEL.search(line))   # a closing citation covers its paragraph
        for s in split_sentences(line):
            if not s.startswith(NOT_CLAIMS) and not LABEL.search(s) and not paragraph_cited:
                uncited.append(s)
    return {
        "has_disclaimer": text.endswith(DISCLAIMER),
        "abstained": abstained,
        "cited_labels": sorted(cited),
        "bad_labels": sorted(n for n in cited if not 1 <= n <= n_passages),
        "uncited_sentences": [] if abstained else uncited,     # after abstaining, the "what passages cover" line is not a claim
    }