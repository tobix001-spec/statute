"""Day 13 experiment: embed title + content for every passage into a separate table `passages_tc` (production
`passages` is untouched). Same model and settings as the corpus: bge-small-en-v1.5, no prefix, normalised.
Run from the repo root:  python scripts/embed_title_content.py"""
import time

import numpy as np
import psycopg
from dotenv import dotenv_values
from pgvector.psycopg import register_vector
from sentence_transformers import SentenceTransformer

from statute.retrieve import with_title

env = dotenv_values(".env")
db = psycopg.connect(host="127.0.0.1", port=env["POSTGRES_PORT"], user=env["POSTGRES_USER"],
                     password=env["POSTGRES_PASSWORD"], dbname=env["POSTGRES_DB"], autocommit=True)
register_vector(db)
db.execute("CREATE TABLE IF NOT EXISTS passages_tc (chunk_id text PRIMARY KEY, embedding vector(384) NOT NULL)")
done = {r[0] for r in db.execute("SELECT chunk_id FROM passages_tc").fetchall()}       # resumable
rows = [r for r in db.execute("SELECT chunk_id, title, content FROM passages ORDER BY chunk_id").fetchall()
        if r[0] not in done]
print(f"{len(done):,} already embedded, {len(rows):,} to go")

model = SentenceTransformer("BAAI/bge-small-en-v1.5", device="cuda")   # max_seq_length 512, as for the corpus
t0, STEP = time.time(), 4096
for i in range(0, len(rows), STEP):
    part = rows[i:i + STEP]
    vecs = model.encode([with_title(t, c) for _, t, c in part], batch_size=128, normalize_embeddings=True)
    with db.cursor().copy("COPY passages_tc (chunk_id, embedding) FROM STDIN WITH (FORMAT BINARY)") as cp:
        cp.set_types(["text", "vector"])
        for (cid, _, _), v in zip(part, vecs):
            cp.write_row((cid, np.asarray(v, dtype=np.float32)))
    print(f"  {i + len(part):,}/{len(rows):,}  {time.time() - t0:.0f}s", flush=True)

print("building HNSW index ...")
db.execute("CREATE INDEX IF NOT EXISTS passages_tc_hnsw ON passages_tc USING hnsw (embedding vector_cosine_ops)")
n = db.execute("SELECT count(*) FROM passages_tc").fetchone()[0]
print(f"passages_tc rows: {n:,} (passages: {db.execute('SELECT count(*) FROM passages').fetchone()[0]:,}); "
      f"total {time.time() - t0:.0f}s")
