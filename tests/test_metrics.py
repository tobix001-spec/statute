import math

from statute.metrics import ndcg_at_k, recall_at_k, rr_at_k

GOLD = {"a": 3, "b": 2, "c": 1}


def test_perfect_ranking_scores_one():
    assert ndcg_at_k(["a", "b", "c"], GOLD) == 1.0
    assert rr_at_k(["a", "b", "c"], GOLD) == 1.0
    assert recall_at_k(["a", "b", "c"], GOLD) == 1.0


def test_nothing_relevant_scores_zero():
    junk = [f"x{i}" for i in range(10)]
    assert ndcg_at_k(junk, GOLD) == rr_at_k(junk, GOLD) == recall_at_k(junk, GOLD) == 0.0


def test_worked_example_by_hand():
    # ranking: junk, c(1), a(3)  ->  DCG = 0 + 1/log2(3) + 3/log2(4)
    r = ["x", "c", "a"]
    ideal = 3 + 2 / math.log2(3) + 1 / 2                      # 4.7619
    assert math.isclose(ndcg_at_k(r, GOLD), (1 / math.log2(3) + 3 / 2) / ideal)
    assert rr_at_k(r, GOLD) == 0.5                            # first relevant at rank 2
    assert rr_at_k(r, GOLD, min_rel=3) == 1 / 3               # first rel=3 at rank 3
    assert math.isclose(recall_at_k(r, GOLD), 2 / 3)          # found a and c, missed b


def test_results_after_rank_10_are_ignored():
    r = [f"x{i}" for i in range(10)] + ["a"]
    assert ndcg_at_k(r, GOLD) == 0.0 and rr_at_k(r, GOLD) == 0.0