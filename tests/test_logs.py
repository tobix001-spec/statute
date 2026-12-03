"""log_request writes one parseable JSON line per answer, with the fields later analysis relies on."""
import json

import statute.logs as logs


def test_log_request_appends_one_record(tmp_path, monkeypatch):
    monkeypatch.setattr(logs, "LOG_DIR", tmp_path)
    res = {"question": "Q?", "answer": "A [1].\n\nGeneral information only, not legal advice.",
           "passages": ["doc#a", "doc#b"], "source_checks": {2: {"status": "verified"}},
           "injection": {"question": [], "passages": {}}, "final_checks": {"abstained": False, "uncited_sentences": []},
           "timings": {"total_s": 1.2}}
    rid1, rid2 = logs.log_request(res), logs.log_request(res, source="web")
    lines = [json.loads(l) for f in tmp_path.glob("requests-*.jsonl") for l in f.open(encoding="utf-8")]
    assert len(lines) == 2 and rid1 != rid2
    assert lines[0]["cited"] == [{"chunk_id": "doc#b", "status": "verified"}]
    assert lines[1]["source"] == "web" and lines[0]["config"]["prompt_version"] == "v1"


def test_log_feedback_keeps_only_known_reasons(tmp_path, monkeypatch):
    monkeypatch.setattr(logs, "LOG_DIR", tmp_path)
    logs.log_feedback("abc", "down", comment="  wrong year  ", reasons=["Too slow", "made-up reason"])
    rec = json.loads(next(tmp_path.glob("feedback-*.jsonl")).read_text(encoding="utf-8"))
    assert rec["request_id"] == "abc" and rec["reasons"] == ["Too slow"] and rec["comment"] == "wrong year"
