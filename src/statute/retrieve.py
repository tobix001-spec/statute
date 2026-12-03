"""Statute's retriever = the adopted Day 6 system: BM25 + bge-small/pgvector, RRF k=60, then bge-reranker-base."""
from __future__ import annotations

import gzip, hashlib, json, zipfile
from collections import defaultdict
from collections.abc import Iterator
from pathlib import Path

import bm25s
import psycopg
from dotenv import dotenv_values
from pgvector.psycopg import register_vector
from sentence_transformers import CrossEncoder, SentenceTransformer

REPO = Path(__file__).resolve().parents[2]
ZIP = REPO / "data/external/uk-statutecorpus_v1.0.zip"
CORPUS = "uk-statutecorpus_v1.0/corpus/uk-statutecorpus_passages_2020-2024_v1.0.jsonl.gz"
CACHE_ROOT = Path.home() / ".cache" / "statute"                   # outside OneDrive
EXPANSION = REPO / "data/processed/expansion"                     # Day 12: extra Acts (scripts/expand_corpus.py)
QUERY_PREFIX = "Represent this sentence for searching relevant passages: "
DEPTH, RRF_K = 100, 60


def with_title(title: str | None, content: str) -> str:
    """Day 13 experiment text: instrument title first, so every chunk names its instrument and the title survives
    the 512-token cut. No prefix when the content already starts with the title (expansion rows do)."""
    title = (title or "").strip()
    return content if not title or content.lstrip().startswith(title) else f"{title}\n{content}"


def expansion_files() -> list[Path]:
    return sorted(EXPANSION.glob("*.jsonl")) if EXPANSION.exists() else []


def iter_corpus() -> Iterator[tuple[str, str]]:
    """(chunk_id, content) for every passage BM25 should index: the corpus zip, then any expansion files.
    The same rows are in the `passages` table, so BM25 and dense search see the same collection."""
    with zipfile.ZipFile(ZIP) as z, z.open(CORPUS) as raw:
        for line in gzip.open(raw, "rt", encoding="utf-8"):
            p = json.loads(line)
            yield p["metadata"]["chunk_id"], p["content"]
    for f in expansion_files():
        for line in f.open(encoding="utf-8"):
            p = json.loads(line)
            yield p["chunk_id"], p["content"]


def bm25_cache_dir() -> Path:
    """bm25_v1 = corpus only (Days 4-11). With expansion files, a new folder named after their names + sizes, so a
    changed collection can never reuse a stale index (the Day 4 cache had no invalidation)."""
    files = expansion_files()
    if not files:
        return CACHE_ROOT / "bm25_v1"
    key = hashlib.sha1("|".join(f"{f.name}:{f.stat().st_size}" for f in files).encode()).hexdigest()[:10]
    return CACHE_ROOT / f"bm25_v2_{key}"


def build_bm25() -> tuple[bm25s.BM25, list[str]]:
    ids, texts = map(list, zip(*iter_corpus()))
    bm = bm25s.BM25(k1=1.5, b=0.75)
    bm.index(bm25s.tokenize(texts, stopwords="english", show_progress=False), show_progress=False)
    return bm, ids


def _load_bm25() -> tuple[bm25s.BM25, list[str]]:
    cache = bm25_cache_dir()
    if (cache / "ids.json").exists():
        return bm25s.BM25.load(str(cache), show_progress=False), json.loads((cache / "ids.json").read_text())
    bm, ids = build_bm25()
    cache.mkdir(parents=True, exist_ok=True)
    bm.save(str(cache), show_progress=False)
    (cache / "ids.json").write_text(json.dumps(ids))
    return bm, ids


class Retriever:
    def __init__(self) -> None:
        self.bm25, self.ids = _load_bm25()
        self.embedder = SentenceTransformer("BAAI/bge-small-en-v1.5", device="cuda")
        self.reranker = CrossEncoder("BAAI/bge-reranker-base", device="cuda", max_length=512)
        env = dotenv_values(REPO / ".env")
        self.db = psycopg.connect(host="127.0.0.1", port=env["POSTGRES_PORT"], user=env["POSTGRES_USER"],
                                  password=env["POSTGRES_PASSWORD"], dbname=env["POSTGRES_DB"], autocommit=True)
        register_vector(self.db)
        self.db.execute("SET hnsw.ef_search = 200")

    def search(self, question: str, k: int = 5) -> list[dict]:
        idx, _ = self.bm25.retrieve(bm25s.tokenize([question], stopwords="english", show_progress=False),
                                    k=DEPTH, show_progress=False)
        bm25_list = [self.ids[i] for i in idx[0].tolist()]
        qvec = self.embedder.encode(QUERY_PREFIX + question, normalize_embeddings=True)
        dense_list = [r[0] for r in self.db.execute(
            "SELECT chunk_id FROM passages ORDER BY embedding <=> %s LIMIT %s", (qvec, DEPTH)).fetchall()]

        fused = defaultdict(float)
        for ranked in (bm25_list, dense_list):
            for rank, pid in enumerate(ranked, start=1):
                fused[pid] += 1.0 / (RRF_K + rank)
        candidates = sorted(fused, key=fused.get, reverse=True)[:DEPTH]

        rows = {r[0]: r for r in self.db.execute(
            "SELECT chunk_id, title, source_url, content FROM passages WHERE chunk_id = ANY(%s)", (candidates,)).fetchall()}
        scores = self.reranker.predict([(question, rows[p][3]) for p in candidates], batch_size=32, show_progress_bar=False)
        best = sorted(zip(candidates, scores), key=lambda x: x[1], reverse=True)[:k]
        return [{"chunk_id": p, "title": rows[p][1], "source_url": rows[p][2], "content": rows[p][3],
                 "rerank_score": float(s)} for p, s in best]