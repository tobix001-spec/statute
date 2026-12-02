"""Day 8 data-quality audit of the 124,796 indexed passages, using the shared rulebook in statute.quality."""
from collections import Counter, defaultdict

import psycopg
from dotenv import dotenv_values

from statute.quality import classify, text_hash, url_part

env = dotenv_values(".env")
with psycopg.connect(host="127.0.0.1", port=env["POSTGRES_PORT"], user=env["POSTGRES_USER"],
                     password=env["POSTGRES_PASSWORD"], dbname=env["POSTGRES_DB"]) as conn:
    rows = conn.execute("SELECT chunk_id, source_url, token_count, content FROM passages").fetchall()

parts, kinds, flags, by_hash = Counter(), Counter(), Counter(), defaultdict(list)
for chunk_id, url, tokens, content in rows:
    parts[url_part(url)] += 1
    q = classify(url, content)
    kinds[q["kind"] if q["kind"] == "law" else f"{q['kind']}: {q['why']}"] += 1
    if q["prospective"]:
        flags["prospective (not yet in force)"] += 1
    if tokens < 20:
        flags["very short (< 20 tokens)"] += 1
    if tokens > 512:
        flags["longer than embedder window (> 512 tokens)"] += 1
    by_hash[text_hash(content)].append(url)

dup_groups = [urls for urls in by_hash.values() if len(urls) > 1]
draft_made = sum(1 for urls in dup_groups if any("/ukdsi/" in u or "/sdsi/" in u for u in urls)
                 and any("/uksi/" in u or "/ssi/" in u for u in urls))
n = len(rows)
print(f"passages: {n:,}\n\nprovision parts (top 12):")
for part, c in parts.most_common(12):
    print(f"  {part:<14} {c:>7,}  ({c / n:.1%})")
print("\ncitable as law?")
for kind, c in kinds.most_common():
    print(f"  {kind:<75} {c:>7,}  ({c / n:.1%})")
print("\nother flags:")
for flag, c in flags.most_common():
    print(f"  {flag:<45} {c:>7,}  ({c / n:.1%})")
print(f"\nexact-duplicate text: {len(dup_groups):,} groups covering {sum(map(len, dup_groups)):,} passages"
      f" (draft + made pairs: {draft_made:,})")
