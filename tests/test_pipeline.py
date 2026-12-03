"""select_passages: non-law and duplicate passages never reach the model's prompt."""
from statute.pipeline import drop_bad_labels, select_passages

U = "https://www.legislation.gov.uk/ssi/2020/154"


def p(i, part, text):
    return {"chunk_id": f"c{i}", "source_url": f"{U}/{part}", "content": text}


def test_skips_signature_note_and_duplicates_then_fills_to_k():
    cands = [p(1, "signature", "Signed by authority of the Scottish Ministers"),
             p(2, "regulation/11", "11.—(1) A registered producer must collect records."),
             p(3, "note", "EXPLANATORY NOTE (This note is not part of the Regulations)"),
             p(4, "regulation/11/made", "11.—(1)  A registered producer must collect records."),   # same text, made copy
             p(5, "regulation/12", "12. A retailer must accept returns."),
             p(6, "regulation/13", "13. A return point operator must pay the deposit.")]
    chosen, skipped = select_passages(cands, k=3)
    assert [c["chunk_id"] for c in chosen] == ["c2", "c5", "c6"]
    assert [s["chunk_id"] for s in skipped] == ["c1", "c3", "c4"]
    assert "duplicate" in skipped[2]["why"]


def test_disclaimer_inside_a_claim_line_appears_once(monkeypatch):
    import statute.pipeline as pl
    from statute.checks import DISCLAIMER

    class FakeRetriever:
        def search(self, q, k):
            return [p(1, "section/13", "13 Direct discrimination. A person discriminates against another if, because "
                                       "of a protected characteristic, A treats B less favourably.") | {"title": "Equality Act 2010"}]
    text = f"A treats B less favourably because of a protected characteristic [P1]. {DISCLAIMER}"
    monkeypatch.setattr(pl, "answer", lambda q, texts: {"answer": text, "first_answer": text, "repaired": False,
                                                        "stripped": False, "seconds": 0.0})
    monkeypatch.setattr(pl, "check_source", lambda passage, client: {"status": "verified"})
    monkeypatch.setattr(pl, "format_citation", lambda passage, check: "Equality Act 2010, section 13 — URL")
    res = pl.ask_statute("What is direct discrimination?", FakeRetriever(), client=None)
    assert res["answer"].count(DISCLAIMER) == 1 and res["answer"].endswith(DISCLAIMER)
    assert "less favourably" in res["answer"] and "Sources:" in res["answer"]


def test_drop_bad_labels_keeps_valid_and_marks_all_invalid():
    assert drop_bad_labels("A must pay [P3, P9].", 8) == "A must pay [P3]."
    assert drop_bad_labels("A must pay [P9].", 8) == "A must pay [P0]."      # P0 never has a source -> line dropped
    assert drop_bad_labels("No labels here.", 8) == "No labels here."
