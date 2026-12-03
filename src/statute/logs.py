"""Day 11: request log — one JSON line per question, so every answer can be traced and analysed later (Huyen Ch. 10).

Stored OUTSIDE the repo and OneDrive (questions may be personal): ~/statute-artifacts/logs/requests-YYYY-MM-DD.jsonl.
Logs record what happened; they are data for analysis, never fed back to the model as instructions.
"""
from __future__ import annotations

import json, os, subprocess, uuid
from datetime import datetime, timezone
from pathlib import Path

from statute.pipeline import K, POOL
from statute.prompting import BACKEND, MODEL, PROMPT_VERSION

LOG_DIR = Path(os.environ.get("STATUTE_LOG_DIR", Path.home() / "statute-artifacts" / "logs"))


def _git_commit() -> str:
    """Short commit hash, plus '-dirty' if tracked files have uncommitted changes (Day 11: first log said 07c5bcd
    although logs.py itself was not committed yet)."""
    repo = Path(__file__).resolve().parents[2]
    try:
        run = lambda *a: subprocess.run(["git", *a], capture_output=True, text=True, cwd=repo, timeout=5).stdout.strip()
        commit = run("rev-parse", "--short", "HEAD") or "unknown"
        return commit + ("-dirty" if run("status", "--porcelain", "--untracked-files=no") else "")
    except (OSError, subprocess.TimeoutExpired):
        return "unknown"


CONFIG = {"backend": BACKEND, "model": MODEL, "prompt_version": PROMPT_VERSION, "k": K, "pool": POOL,
          "commit": _git_commit()}       # read once at start-up: which code and settings produced each answer


def log_request(res: dict, source: str = "cli") -> str:
    """Append one record for a finished ask_statute() result; return its request id (used later for feedback)."""
    now = datetime.now(timezone.utc)
    rid = uuid.uuid4().hex[:12]
    checks = res.get("source_checks", {})
    record = {
        "request_id": rid, "time_utc": now.isoformat(timespec="seconds"), "source": source, "config": CONFIG,
        "question": res["question"], "answer": res["answer"],
        "abstained": bool(res.get("final_checks", {}).get("abstained")),
        "cited": [{"chunk_id": res["passages"][int(n) - 1], "status": c.get("status")} for n, c in checks.items()],
        "retrieved": res.get("passages", []),
        "injection_flagged": bool(res["injection"]["question"] or res["injection"]["passages"]),
        "repaired": res.get("repaired"), "stripped": bool(res.get("stripped")),
        "unsupported_dropped": len(res.get("unsupported", [])),
        "uncited_final": len(res.get("final_checks", {}).get("uncited_sentences", [])),
        "timings": res.get("timings", {}),
    }
    _append(f"requests-{now:%Y-%m-%d}.jsonl", record)
    return rid


REASONS = ["Wrong or irrelevant law", "Missing part of the answer", "Should have answered (said no provision)",
           "Citation does not support the claim", "Hard to understand", "Too slow"]


def log_feedback(request_id: str, rating: str, comment: str = "", source: str = "ui", reasons: list[str] | None = None) -> None:
    """User feedback on one answer, joined to its request record by request_id (rating: 'up' or 'down').
    A thumbs-down may be followed by a second record with reasons/comment; the report keeps the latest per request."""
    now = datetime.now(timezone.utc)
    _append(f"feedback-{now:%Y-%m-%d}.jsonl", {"request_id": request_id, "time_utc": now.isoformat(timespec="seconds"),
                                               "rating": rating, "reasons": [r for r in (reasons or []) if r in REASONS],
                                               "comment": comment.strip()[:1000], "source": source})


def _append(name: str, record: dict) -> None:
    LOG_DIR.mkdir(parents=True, exist_ok=True)
    with (LOG_DIR / name).open("a", encoding="utf-8") as f:
        f.write(json.dumps(record, ensure_ascii=False) + "\n")
