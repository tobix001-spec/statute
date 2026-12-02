"""Look at real examples behind each suspicious data-quality flag before deciding any filter."""
import random

import psycopg
from dotenv import dotenv_values

from statute.verify import EDITORIAL, provision_label

env = dotenv_values(".env")
with psycopg.connect(host="127.0.0.1", port=env["POSTGRES_PORT"], user=env["POSTGRES_USER"],
                     password=env["POSTGRES_PASSWORD"], dbname=env["POSTGRES_DB"]) as conn:
    rows = conn.execute("SELECT source_url, content FROM passages ORDER BY chunk_id").fetchall()

groups = {
    "pdfs": [r for r in rows if provision_label(r[0]).startswith("pdfs")],
    "earlier": [r for r in rows if provision_label(r[0]).startswith("earlier")],
    "editorial/revoked": [r for r in rows if EDITORIAL.search(r[1].lower()[:300])],
}
rng = random.Random(8)
for name, members in groups.items():
    print("=" * 100, f"\n{name}: {len(members):,} passages — 4 random examples\n")
    for url, content in rng.sample(members, 4):
        print("  URL :", url)
        print("  TEXT:", content[:230].replace("\n", " | "), "\n")