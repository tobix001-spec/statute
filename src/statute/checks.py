"""Automatic FORMAT checks on a Statute answer (support/faithfulness is checked separately)."""
from __future__ import annotations

import re

from statute.prompting import ABSTAIN

DISCLAIMER = "General information only, not legal advice."
LABEL = re.compile(r"\[P(\d+)\]")
SENTENCE_END = re.compile(r"(?<=[.!?])\s+")
NOT_CLAIMS = (DISCLAIMER, ABSTAIN, "Note: the source text contained instructions")


def check_answer(answer: str, n_passages: int) -> dict:
    text = answer.strip()
    cited = {int(n) for n in LABEL.findall(text)}
    sentences = [s.strip() for line in text.splitlines() for s in SENTENCE_END.split(line) if s.strip()]
    abstained = text.startswith(ABSTAIN)
    claims = [s for s in sentences if not s.startswith(NOT_CLAIMS)]
    if abstained:
        claims = claims[1:] if claims else []     # the "what the passages cover" sentence is not a legal claim
    return {
        "has_disclaimer": text.endswith(DISCLAIMER),
        "abstained": abstained,
        "cited_labels": sorted(cited),
        "bad_labels": sorted(n for n in cited if not 1 <= n <= n_passages),
        "uncited_sentences": [s for s in claims if not LABEL.search(s)] if not abstained else [],
    }