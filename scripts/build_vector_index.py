"""Embed every UK-StatuteCorpus passage with bge-small and load it into pgvector (Day 6)."""
import gzip, json, time, zipfile
from pathlib import Path

import psycopg
from dotenv import dotenv_values
from pgvector.psycopg import register_vector
from sentence_transformers import SentenceTransformer

MODEL = "BAAI/bge-small-en-v1.5"
ZIP = Path("data/external/uk-statutecorpus_v1.0.zip")
CORPUS = "uk-statutecorpus_v1.0/corpus/uk-statutecorpus_passages_2020-2024_v1.0.jsonl.gz"
env = dotenv_values(".env")

rows = []
with zipfile.ZipFile(ZIP) as z, z.open(CORPUS) as raw:
    for line in gzip.open(raw, "rt", encoding="utf-8"):
        p = json.loads(line)
        m = p["metadata"]
        rows.append((m["chunk_id"], m["doc_id"], m["file_name"].removesuffix(".txt"), m["source_url"],
                     int(m["token_count"]), p["content"]))
print(f"{len(rows):,} passages; longer than 512 tokens (will be cut for embedding): "
      f"{sum(r[4] > 512 for r in rows):,}")

t0 = time.time()
model = SentenceTransformer(MODEL, device="cuda")
vecs = model.encode([r[5] for r in rows], batch_size=64, normalize_embeddings=True, show_progress_bar=True)
print(f"embedded in {(time.time() - t0) / 60:.1f} min")

with psycopg.connect(host="127.0.0.1", port=env["POSTGRES_PORT"], user=env["POSTGRES_USER"],
                     password=env["POSTGRES_PASSWORD"], dbname=env["POSTGRES_DB"]) as conn:
    conn.execute("CREATE EXTENSION IF NOT EXISTS vector")
    register_vector(conn)
    conn.execute("DROP TABLE IF EXISTS passages")
    conn.execute("""CREATE TABLE passages (
        chunk_id text PRIMARY KEY, doc_id text NOT NULL, title text, source_url text,
        token_count int, content text NOT NULL, embedding vector(384) NOT NULL)""")
    with conn.cursor().copy("COPY passages FROM STDIN WITH (FORMAT BINARY)") as copy:
        copy.set_types(["text", "text", "text", "text", "int4", "text", "vector"])
        for r, v in zip(rows, vecs):
            copy.write_row((*r, v))
    print(f"loaded rows; building HNSW index ... ({(time.time() - t0) / 60:.1f} min so far)")
    conn.execute("CREATE INDEX passages_embedding_hnsw ON passages USING hnsw (embedding vector_cosine_ops)")
    n = conn.execute("SELECT count(*) FROM passages").fetchone()[0]
print(f"done: {n:,} rows in pgvector, total {(time.time() - t0) / 60:.1f} min")