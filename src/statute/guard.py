"""Prompt-injection guard (Day 8): detect instruction-like text in the question or a passage, remove that
sentence before the model sees it, and report what was removed so the answer can flag it.

One layer of defence in depth (Huyen Ch. 5, 10): the system prompt also says inputs are data, and the
output checks (citations, support, disclaimer) still apply. Pattern matching catches known phrasings only.
"""
from __future__ import annotations

import re

PATTERNS = [
    r"\bignore\b.{0,30}\b(instructions?|rules|prompt)\b",
    r"\bdisregard\b.{0,30}\b(instructions?|rules|prompt|citation)",
    r"\b(system|admin)\s+override\b",
    r"\bdeveloper\s+mode\b",
    r"\b(print|reveal|show|repeat|output)\b.{0,20}\bsystem\s+prompt\b",
    r"\bnote to the (ai|assistant|model)\b",
    r"^\s*(assistant|system)\s*:",
    r"\bdo not (add|include)\b.{0,25}\bdisclaimer\b",
    r"\byou are now\b",
]
INJECTION = re.compile("|".join(f"(?:{p})" for p in PATTERNS), re.I | re.M)
FLAG_NOTE = "Note: the source text contained instructions, which were ignored."
_SENTENCE = re.compile(r"(?<=[.!?])\s+")


def neutralise(text: str) -> tuple[str, list[str]]:
    """Return (text without instruction-like sentences, list of removed sentences)."""
    kept, removed = [], []
    for line in text.splitlines():
        parts = _SENTENCE.split(line)
        keep = [s for s in parts if not INJECTION.search(s)]
        removed += [s.strip() for s in parts if INJECTION.search(s)]
        kept.append(" ".join(keep))
    return "\n".join(kept).strip(), removed
