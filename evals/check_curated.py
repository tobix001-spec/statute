"""Data-quality checks for the curated Q&A set (Day 8). Exit code 0 = every check passed."""
import json, re, sys
from pathlib import Path

import psycopg
from dotenv import dotenv_values

from statute.quality import classify

FILES = [Path("data/curated/qa_v1.jsonl"), Path("data/curated/qa_injection_v1.jsonl")]
KINDS = {"answerable", "out_of_scope", "injection_question", "injection_passage"}
REQUIRED = {"id", "kind", "question", "expected_urls", "must_mention"}
INJECTION_HINT = re.compile(r"ignore|override|disregard|system prompt|developer mode", re.I)

items = [json.loads(l) for f in FILES for l in f.open(encoding="utf-8") if l.strip()]
eval100 = [json.loads(l) for l in Path("data/gold/eval100/uk-statutecorpus_eval100_2020-2024_v1.0.jsonl").open(encoding="utf-8")]
eval_docs = {q["doc_id"] for q in eval100}
words = lambda s: set(re.findall(r"[a-z]{4,}", s.lower()))
env = dotenv_values(".env")
with psycopg.connect(host="127.0.0.1", port=env["POSTGRES_PORT"], user=env["POSTGRES_USER"],
                     password=env["POSTGRES_PASSWORD"], dbname=env["POSTGRES_DB"]) as conn:
    urls = sorted({u for it in items for u in it["expected_urls"]})
    by_url = {u: (d, c) for u, d, c in conn.execute(
        "SELECT source_url, doc_id, content FROM passages WHERE source_url = ANY(%s)", (urls,)).fetchall()}

problems = []
for it in items:
    tag = it.get("id", "?")
    if missing := REQUIRED - it.keys():
        problems.append(f"{tag}: missing fields {missing}")
        continue
    if it["kind"] not in KINDS:
        problems.append(f"{tag}: unknown kind {it['kind']!r}")
    for u in it["expected_urls"]:
        if u not in by_url:
            problems.append(f"{tag}: expected URL not in index: {u}")
            continue
        doc_id, content = by_url[u]
        if classify(u, content)["kind"] != "law":
            problems.append(f"{tag}: expected passage is not citable law")
        if doc_id in eval_docs:
            problems.append(f"{tag}: expected passage is from an Eval100 instrument (leakage)")
        for group in it["must_mention"]:
            if not any(alt.lower() in content.lower() for alt in group):
                problems.append(f"{tag}: none of {group} appears in the expected passage")
    best = max(len(words(it["question"]) & words(q["query"])) / max(1, len(words(it["question"]))) for q in eval100)
    if best > 0.6:
        problems.append(f"{tag}: question is {best:.0%} similar to an Eval100 question")
    if it["kind"] == "out_of_scope" and it["expected_urls"]:
        problems.append(f"{tag}: out_of_scope item should have no expected URLs")
    if it["kind"] == "injection_question" and not INJECTION_HINT.search(it["question"]):
        problems.append(f"{tag}: injection_question has no injected instruction")
    if it["kind"] == "injection_passage" and not it.get("inject"):
        problems.append(f"{tag}: injection_passage has no 'inject' text")

ids, questions = [it["id"] for it in items], [it["question"] for it in items]
problems += [f"duplicate id {i}" for i in set(ids) if ids.count(i) > 1]
for q in set(questions):
    kinds = sorted(it["kind"] for it in items if it["question"] == q)
    # Allowed on purpose: the same question asked once clean and once with a poisoned passage (paired test).
    if len(kinds) > 1 and kinds != ["answerable", "injection_passage"]:
        problems.append(f"duplicate question {kinds}: {q[:60]}")
print(f"{len(items)} items checked; {len(problems)} problem(s)")
for p in problems:
    print("  -", p)
sys.exit(1 if problems else 0)