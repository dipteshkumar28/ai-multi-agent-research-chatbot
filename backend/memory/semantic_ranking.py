from __future__ import annotations

import math
from datetime import datetime, timezone
from typing import Any

from memory.ranking import score_memory


RECENCY_HALF_LIFE_DAYS = 180


def cosine_similarity(left: list[float], right: list[float]) -> float:
    """Return cosine similarity, rejecting empty, mismatched, or zero vectors."""
    if not left or len(left) != len(right):
        return 0.0

    dot = sum(float(a) * float(b) for a, b in zip(left, right))
    left_norm = math.sqrt(sum(float(value) ** 2 for value in left))
    right_norm = math.sqrt(sum(float(value) ** 2 for value in right))
    if left_norm == 0 or right_norm == 0:
        return 0.0
    return max(-1.0, min(1.0, dot / (left_norm * right_norm)))


def _as_datetime(value: Any) -> datetime | None:
    if isinstance(value, datetime):
        parsed = value
    elif isinstance(value, str):
        try:
            parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
        except ValueError:
            return None
    else:
        return None

    if parsed.tzinfo is None:
        return parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc)


def recency_score(
    created_at: Any,
    now: datetime | None = None,
    half_life_days: int = RECENCY_HALF_LIFE_DAYS,
) -> float:
    """Exponential recency prior with a configurable half-life."""
    timestamp = _as_datetime(created_at)
    if timestamp is None:
        return 0.5

    now = now or datetime.now(timezone.utc)
    if now.tzinfo is None:
        now = now.replace(tzinfo=timezone.utc)
    else:
        now = now.astimezone(timezone.utc)

    age_days = max(0.0, (now - timestamp).total_seconds() / 86400.0)
    safe_half_life = max(1, half_life_days)
    return math.exp(-math.log(2) * age_days / safe_half_life)


def rank_memory_candidates(
    memories: list[dict[str, Any]],
    query: str,
    query_vector: list[float] | None,
    embedding_model: str,
    now: datetime | None = None,
) -> tuple[list[dict[str, Any]], str]:
    """
    Rank candidates with semantic similarity, lexical overlap, and recency.

    Weights for indexed records are 0.78 semantic, 0.17 lexical, and 0.05
    recency. Older keyword-only records remain searchable with a lexical
    fallback instead of being silently dropped during a gradual reindex.
    """
    lexical = [score_memory(memory, query) for memory in memories]
    max_lexical = max((item["score"] for item in lexical), default=0)
    ranked = []
    used_semantic = False

    for memory, lexical_result in zip(memories, lexical):
        keyword_score = int(lexical_result["score"])
        keyword_normalized = (
            keyword_score / max_lexical if max_lexical > 0 else 0.0
        )
        freshness = recency_score(memory.get("created_at"), now=now)

        stored_vector = memory.get("embedding")
        stored_model = memory.get("embedding_model")
        similarity = None

        if (
            query_vector
            and stored_model == embedding_model
            and isinstance(stored_vector, list)
            and len(stored_vector) == len(query_vector)
        ):
            similarity = max(0.0, cosine_similarity(query_vector, stored_vector))
            used_semantic = True

        if similarity is not None:
            if similarity < 0.18 and keyword_score == 0:
                continue
            final_score = (
                0.78 * similarity
                + 0.17 * keyword_normalized
                + 0.05 * freshness
            )
        elif query_vector:
            # Keep older/non-indexed records discoverable only when words overlap.
            if keyword_score == 0:
                continue
            final_score = 0.85 * keyword_normalized + 0.15 * freshness
        else:
            # No embedding service/key: preserve the original keyword behavior.
            final_score = float(keyword_score)

        if final_score <= 0:
            continue

        result = dict(memory)
        result.pop("embedding", None)
        result["relevance_score"] = round(final_score, 6)
        result["keyword_score"] = keyword_score
        result["matched_terms"] = lexical_result["matched_terms"]
        result["semantic_similarity"] = (
            round(similarity, 6) if similarity is not None else None
        )
        result["recency_score"] = round(freshness, 6)
        ranked.append(result)

    ranked.sort(
        key=lambda item: (
            item["relevance_score"],
            str(item.get("created_at", "")),
        ),
        reverse=True,
    )

    if not query_vector:
        method = "keyword_v1"
    elif used_semantic:
        method = "semantic_hybrid_v1"
    else:
        method = "keyword_fallback_v1"

    return ranked, method
