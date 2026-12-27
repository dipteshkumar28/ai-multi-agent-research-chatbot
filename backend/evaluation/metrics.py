from __future__ import annotations


def recall_at_k(ranked_ids: list[str], relevant_ids: list[str], k: int) -> float:
    relevant = set(relevant_ids)
    if not relevant:
        return 0.0
    return len(set(ranked_ids[:k]) & relevant) / len(relevant)


def reciprocal_rank_at_k(ranked_ids: list[str], relevant_ids: list[str], k: int) -> float:
    relevant = set(relevant_ids)
    for index, item_id in enumerate(ranked_ids[:k], start=1):
        if item_id in relevant:
            return 1.0 / index
    return 0.0


def ndcg_at_k(ranked_ids: list[str], relevant_ids: list[str], k: int) -> float:
    relevant = set(relevant_ids)
    if not relevant:
        return 0.0

    dcg = sum(
        1.0 / __import__("math").log2(index + 1)
        for index, item_id in enumerate(ranked_ids[:k], start=1)
        if item_id in relevant
    )
    ideal_hits = min(len(relevant), k)
    idcg = sum(
        1.0 / __import__("math").log2(index + 1)
        for index in range(1, ideal_hits + 1)
    )
    return dcg / idcg if idcg else 0.0


def evaluate_ranked_queries(
    ranked_query_ids: list[list[str]],
    relevant_query_ids: list[list[str]],
    k: int = 3,
) -> dict[str, float]:
    """Calculate macro-averaged retrieval metrics for a labelled query set."""
    if len(ranked_query_ids) != len(relevant_query_ids):
        raise ValueError("Ranked and relevant query counts must match.")
    if not ranked_query_ids:
        return {"recall_at_k": 0.0, "mrr_at_k": 0.0, "ndcg_at_k": 0.0}

    count = len(ranked_query_ids)
    recall = sum(
        recall_at_k(ranked, relevant, k)
        for ranked, relevant in zip(ranked_query_ids, relevant_query_ids)
    ) / count
    mrr = sum(
        reciprocal_rank_at_k(ranked, relevant, k)
        for ranked, relevant in zip(ranked_query_ids, relevant_query_ids)
    ) / count
    ndcg = sum(
        ndcg_at_k(ranked, relevant, k)
        for ranked, relevant in zip(ranked_query_ids, relevant_query_ids)
    ) / count

    return {
        "recall_at_k": round(recall, 6),
        "mrr_at_k": round(mrr, 6),
        "ndcg_at_k": round(ndcg, 6),
    }
