"""Reciprocal Rank Fusion: RRF(d) = sum over rankings i of 1 / (k + rank_i(d)), ranks from 1."""


import math


def ranks_from_scores(scores: list[float]) -> list[int]:
    """Rank position (1 = best) of each item; ties broken by original order."""
    if not all(math.isfinite(score) for score in scores):
        raise ValueError("scores must all be finite numbers.")
    order = sorted(range(len(scores)), key=lambda i: (-scores[i], i))
    ranks = [0] * len(scores)
    for position, index in enumerate(order, start=1):
        ranks[index] = position
    return ranks


def reciprocal_rank_fusion(rankings: list[list[int]], k: int = 60) -> list[float]:
    """rankings: for each method, the rank of every item (same item order in each).
    Returns the RRF score of every item."""
    if k < 1:
        raise ValueError("k must be a positive integer.")
    if not rankings:
        return []
    count = len(rankings[0]) if rankings else 0
    if any(len(ranks) != count for ranks in rankings):
        raise ValueError("all rankings must contain the same number of items.")
    if any(not isinstance(rank, int) or isinstance(rank, bool) or rank < 1 for ranks in rankings for rank in ranks):
        raise ValueError("ranks must be positive integers.")
    return [sum(1.0 / (k + ranks[i]) for ranks in rankings) for i in range(count)]
