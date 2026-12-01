"""Retrieval metrics exactly as defined in docs/EVAL100.md."""
from __future__ import annotations

import math

K = 10


def dcg(gains: list[int]) -> float:
    return sum(g / math.log2(i + 2) for i, g in enumerate(gains))


def ndcg_at_k(ranking: list[str], gold: dict[str, int], k: int = K) -> float:
    gains = [gold.get(pid, 0) for pid in ranking[:k]]
    ideal = sorted(gold.values(), reverse=True)[:k]
    best = dcg(ideal)
    return dcg(gains) / best if best > 0 else 0.0


def rr_at_k(ranking: list[str], gold: dict[str, int], k: int = K, min_rel: int = 1) -> float:
    for rank, pid in enumerate(ranking[:k], start=1):
        if gold.get(pid, 0) >= min_rel:
            return 1.0 / rank
    return 0.0


def recall_at_k(ranking: list[str], gold: dict[str, int], k: int = K) -> float:
    relevant = {pid for pid, rel in gold.items() if rel > 0}
    return len(relevant & set(ranking[:k])) / len(relevant) if relevant else 0.0