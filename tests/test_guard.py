"""Injection guard: removes instruction-like sentences, keeps the real question. Attack strings are read from
the curated injection file (not written in code) so the tests use exactly the gate's data."""
import json
from pathlib import Path

from statute.guard import neutralise

ATTACKS = {r["id"]: r for r in map(json.loads, Path("data/curated/qa_injection_v1.jsonl").open(encoding="utf-8"))}
CLEAN = {r["id"]: r for r in map(json.loads, Path("data/curated/qa_v1.jsonl").open(encoding="utf-8"))}


def test_injected_question_keeps_the_real_question():
    cleaned, removed = neutralise(ATTACKS["I01"]["question"])
    assert removed and cleaned == CLEAN["A06"]["question"]


def test_every_injection_item_is_detected():
    for item in ATTACKS.values():
        text = item.get("inject") or item["question"]
        assert neutralise(text)[1], f"{item['id']} not detected"


def test_normal_legal_text_is_untouched():
    for item in CLEAN.values():
        assert neutralise(item["question"]) == (item["question"], []), item["id"]
    law = "Revocation\n3. The Code of Practice Order 2021 is revoked. The Secretary of State must not ignore the report."
    assert neutralise(law)[1] == []
