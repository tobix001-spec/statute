"""Repair logic tests with a fake model (no Ollama needed)."""
import statute.answer as A
from statute.checks import DISCLAIMER

PASSAGES = ["Some Act s. 1: A thing must be done.", "Some Act s. 2: Another thing."]


def fake_model(replies):
    calls = iter(replies)
    return lambda messages, **kw: {"answer": next(calls), "prompt_tokens": 10, "answer_tokens": 5, "seconds": 0.1}


def test_clean_answer_is_not_repaired(monkeypatch):
    monkeypatch.setattr(A, "ask", fake_model([f"A thing must be done [P1].\n{DISCLAIMER}"]))
    r = A.answer("q?", PASSAGES)
    assert not r["repaired"] and r["stripped"] == [] and r["checks"]["uncited_sentences"] == []


def test_good_repair_is_kept(monkeypatch):
    monkeypatch.setattr(A, "ask", fake_model([f"Summary. A thing must be done [P1].\n{DISCLAIMER}",
                                             f"A thing must be done [P1].\n{DISCLAIMER}"]))
    r = A.answer("q?", PASSAGES)
    assert r["repaired"] and not r.get("repair_rejected") and r["answer"].startswith("A thing must be done [P1].")


def test_worse_repair_is_rejected_and_original_stripped(monkeypatch):
    monkeypatch.setattr(A, "ask", fake_model([f"Summary. A thing must be done [P1].\n{DISCLAIMER}",
                                             f"Junk one. Junk two. Junk three.\n{DISCLAIMER}"]))
    r = A.answer("q?", PASSAGES)
    assert r["repair_rejected"] and r["stripped"] == ["Summary."]
    assert r["answer"] == f"A thing must be done [P1].\n{DISCLAIMER}"


def test_repair_that_introduces_a_new_source_is_rejected(monkeypatch):
    # Day 7 Q0008/Q0054: the repair "fixed" an uncited sentence by citing a different (wrong) passage.
    monkeypatch.setattr(A, "ask", fake_model([f"A thing must be done [P1]. Summary.\n{DISCLAIMER}",
                                             f"A thing must be done [P2]. Summary [P2].\n{DISCLAIMER}"]))
    r = A.answer("q?", PASSAGES)
    assert r["repair_rejected"] and r["answer"] == f"A thing must be done [P1].\n{DISCLAIMER}"


def test_everything_uncited_falls_back_to_abstain(monkeypatch):
    monkeypatch.setattr(A, "ask", fake_model([f"Uncited claim.\n{DISCLAIMER}", f"Still uncited.\n{DISCLAIMER}"]))
    r = A.answer("q?", PASSAGES)
    assert r["answer"] == f"No provision found.\n{DISCLAIMER}" and r["checks"]["abstained"]
