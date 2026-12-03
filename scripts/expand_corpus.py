"""Day 12: add core Acts outside UK-StatuteCorpus (2020-2024) to Statute's collection.

legislation.gov.uk /data.xml (OGL v3.0; current revised version, dct:valid recorded) -> clml.parse_act ->
one passage per section / schedule paragraph, in the corpus's own shape -> embedded exactly like the corpus
(bge-small, no prefix, normalised) -> `passages` table + data/processed/expansion/acts_v1.jsonl (BM25 reads that).
Safe to re-run: Acts already fetched are reused; rows already in the table are skipped.
"""
import hashlib, json, time
from collections import Counter
from pathlib import Path

import httpx
import psycopg
from dotenv import dotenv_values
from pgvector.psycopg import register_vector
from sentence_transformers import SentenceTransformer

from statute.clml import parse_act
from statute.fetch import fetch_act
from statute.retrieve import EXPANSION, REPO

ACTS = ["ukpga/1996/18",   # Employment Rights Act 1996
        "ukpga/2010/15",   # Equality Act 2010
        "ukpga/1985/70",   # Landlord and Tenant Act 1985
        "ukpga/1988/50",   # Housing Act 1988
        "ukpga/2015/15",   # Consumer Rights Act 2015
        "ukpga/2018/12"]   # Data Protection Act 2018
OUT = EXPANSION / "acts_v1.jsonl"

client = httpx.Client(headers={"User-Agent": "statute-research-client/0.1"}, timeout=300, follow_redirects=True)
rows, skipped, versions = [], Counter(), {}
for i, act in enumerate(ACTS):
    cached = sorted(Path("data/raw", act).glob("*.xml"))
    xml = cached[-1] if cached else fetch_act(act, client)          # Day 2 fetcher: saves XML + provenance JSON
    if not cached and i < len(ACTS) - 1:
        time.sleep(2)                                                # be polite to legislation.gov.uk
    provs = parse_act(xml)
    versions[act] = provs[0].version_date
    doc_id = "ext:" + act.replace("/", ":")                          # "ext:" marks rows added after the corpus
    for p in provs:
        if p.kind not in ("section", "schedule-paragraph"):
            skipped["not a section or schedule paragraph"] += 1
        elif p.status != "in-force-text":
            skipped[p.status] += 1                                   # repealed text, or prospective (not in force)
        elif not p.text.strip():
            skipped["empty"] += 1
        else:
            where = p.heading_path[0] if p.kind == "schedule-paragraph" and p.heading_path else None
            content = "\n".join(x for x in (where, p.number, p.title, p.text) if x)   # corpus style: number, heading, text
            rows.append({"chunk_id": f"{doc_id}#{hashlib.sha1(p.provision_id.encode()).hexdigest()[:15]}",
                         "doc_id": doc_id, "title": p.act_title, "source_url": p.url, "content": content,
                         "version_date": p.version_date, "provision_id": p.provision_id})
    print(f"{act}: {provs[0].act_title} (version {provs[0].version_date}) -> "
          f"{sum(r['doc_id'] == doc_id for r in rows)} passages")
print(f"skipped: {dict(skipped)}")

embedder = SentenceTransformer("BAAI/bge-small-en-v1.5", device="cuda")
for r in rows:
    r["token_count"] = len(embedder.tokenizer(r["content"])["input_ids"])
vecs = embedder.encode([r["content"] for r in rows], batch_size=64, normalize_embeddings=True, show_progress_bar=True)

env = dotenv_values(REPO / ".env")                                   # same connection settings as the Retriever
db = psycopg.connect(host="127.0.0.1", port=env["POSTGRES_PORT"], user=env["POSTGRES_USER"],
                     password=env["POSTGRES_PASSWORD"], dbname=env["POSTGRES_DB"], autocommit=True)
register_vector(db)
before = db.execute("SELECT count(*) FROM passages").fetchone()[0]
with db.cursor() as cur:
    cur.executemany("INSERT INTO passages (chunk_id, doc_id, title, source_url, token_count, content, embedding) "
                    "VALUES (%s, %s, %s, %s, %s, %s, %s) ON CONFLICT (chunk_id) DO NOTHING",
                    [(r["chunk_id"], r["doc_id"], r["title"], r["source_url"], r["token_count"], r["content"], v)
                     for r, v in zip(rows, vecs)])
after = db.execute("SELECT count(*) FROM passages").fetchone()[0]

OUT.parent.mkdir(parents=True, exist_ok=True)
with OUT.open("w", encoding="utf-8") as f:
    for r in rows:
        f.write(json.dumps(r, ensure_ascii=False) + "\n")
(OUT.with_suffix(".versions.json")).write_text(json.dumps(versions, indent=1))
print(f"passages table: {before:,} -> {after:,} (+{after - before:,}); wrote {OUT} ({len(rows):,} rows)")
