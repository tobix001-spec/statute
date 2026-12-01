"""Gate check: 5 random passages vs their legislation.gov.uk source (text, URL, version)."""
import random, re, time
from pathlib import Path

import httpx
import psycopg
from dotenv import dotenv_values
from lxml import etree

env = dotenv_values(".env")
NS = {"dct": "http://purl.org/dc/terms/"}


def norm(s: str) -> str:
    s = s.replace("“", '"').replace("”", '"').replace("’", "'").replace("—", "-").replace("–", "-")
    return re.sub(r"\s+", " ", s).strip().lower()


def words(s: str) -> list[str]:
    return re.findall(r"[a-z]{2,}", s)          # letters only: ignores numbering and punctuation layout


def shingles(ws: list[str], n: int = 5) -> set[str]:
    return {" ".join(ws[i:i + n]) for i in range(len(ws) - n + 1)}


with psycopg.connect(host="127.0.0.1", port=env["POSTGRES_PORT"], user=env["POSTGRES_USER"],
                     password=env["POSTGRES_PASSWORD"], dbname=env["POSTGRES_DB"]) as conn:
    docs = conn.execute("SELECT count(DISTINCT doc_id) FROM passages").fetchone()[0]
    ids = [r[0] for r in conn.execute("SELECT chunk_id FROM passages ORDER BY chunk_id").fetchall()]
    picks = random.Random(6).sample(ids, 5)                      # fixed seed -> same 5 every run
    rows = conn.execute("SELECT chunk_id, title, source_url, content FROM passages WHERE chunk_id = ANY(%s)",
                        (picks,)).fetchall()
print(f"instruments (distinct doc_id) in pgvector: {docs:,}\n")

with httpx.Client(headers={"User-Agent": "statute-research-client/0.1"}, timeout=120, follow_redirects=True) as c:
    for chunk_id, title, url, content in rows:
        resp = c.get(url.rstrip("/") + "/data.xml")
        time.sleep(1.5)
        if resp.status_code != 200:
            print(f"HTTP {resp.status_code}  {url}\n")
            continue
        root = etree.fromstring(resp.content)
        source = norm(" ".join(root.itertext()))
        body = norm(content)
        # Compare WORDS, not characters: CLML stores numbers as <Pnumber>1</Pnumber> while the corpus
        # has the rendered "(1)" / "25.—", so character snippets fail even when the wording is identical.
        mine, theirs = shingles(words(body)), shingles(words(source))
        overlap = len(mine & theirs) / max(1, len(mine))
        editorial = bool(re.search(r"\btextual amendments\b|\brevoked\b", body[:300]))
        print(f"{chunk_id}\n  {title}\n  {url}")
        print(f"  version: {'as made' if url.rstrip('/').endswith('/made') else 'latest (revised)'}"
              f" | source dct:valid={root.findtext('.//dct:valid', namespaces=NS)}")
        print(f"  text match: {overlap:.0%} of 5-word sequences found in source"
              f"{'  | WARNING: editorial/revoked text, not law' if editorial else ''}\n")