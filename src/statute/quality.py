"""Is this passage citable law? One shared rulebook for the verifier, the prompt builder and the audit.

Rules come from the Day 8 data-quality audit (scripts/data_quality.py, scripts/inspect_flags.py):
- note / signature / earlier-orders / pdfs URLs are not provisions ("This note is not part of the Regulations").
- Repealed text is marked editorially: "Textual Amendments", a leading F-number, dot leaders, or "(revoked)" titles.
- The bare word "revoked" is NOT a marker: 1,155 operative "X is revoked" provisions were wrongly flagged on Day 7.
"""
from __future__ import annotations

import hashlib
import re

NOT_LAW_PARTS = {"note": "explanatory note — not part of the legislation", "signature": "signature block",
                 "earlier": "note as to earlier commencement — not part of the legislation",
                 "pdfs": "whole-instrument PDF copy, not a single provision"}
REPEALED = re.compile(r"textual amendments|\(revoked\)|^\s*f\d+|(?:\.\s){4,}", re.M)
PROSPECTIVE = re.compile(r"^\s*prospective\b")


def url_part(url: str) -> str:
    """'https://www.legislation.gov.uk/uksi/2022/1169/regulation/25' -> 'regulation'"""
    parts = [p for p in url.rstrip("/").split("/")[6:] if p not in ("made", "enacted")]
    return parts[0].split("-")[0] if parts else "whole"


def classify(url: str, content: str) -> dict:
    head = content.lower()[:300]
    part = url_part(url)
    if part in NOT_LAW_PARTS:
        kind, why = "not_law", NOT_LAW_PARTS[part]
    elif REPEALED.search(head):
        kind, why = "repealed", "repealed or revoked text (editorial marker)"
    else:
        kind, why = "law", None
    return {"kind": kind, "why": why, "prospective": bool(PROSPECTIVE.search(head))}


def text_hash(content: str) -> str:
    """Same text (ignoring whitespace) -> same hash; used to drop draft/made duplicates."""
    return hashlib.sha256(re.sub(r"\s+", " ", content).strip().encode()).hexdigest()