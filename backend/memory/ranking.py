import re
from typing import Any


_STOP_WORDS = {
    "about", "after", "also", "and", "are", "because", "been", "before",
    "being", "between", "could", "does", "during", "from", "have", "into",
    "its", "more", "most", "only", "other", "should", "that", "their",
    "there", "these", "they", "this", "those", "through", "using", "was",
    "were", "what", "when", "where", "which", "while", "with", "would",
}


def tokenize(text: str) -> set[str]:
    """Return normalized terms suitable for simple lexical retrieval."""
    return {
        token
        for token in re.findall(r"[a-z0-9][a-z0-9._-]*", (text or "").casefold())
        if len(token) >= 3 and token not in _STOP_WORDS
    }


def score_memory(memory: dict[str, Any], query: str) -> dict[str, Any]:
    """
    Score a memory against a query and explain which terms matched.

    This is intentionally transparent keyword retrieval for milestone 1;
    it is not semantic/vector search and does not claim factual verification.
    """
    query_terms = tokenize(query)
    if not query_terms:
        return {"score": 0, "matched_terms": []}

    topic_terms = tokenize(str(memory.get("topic", "")))
    tag_terms = tokenize(" ".join(memory.get("tags") or []))
    reasoning_terms = tokenize(str(memory.get("reasoning") or ""))
    content_terms = tokenize(str(memory.get("content", "")))

    matched_terms = query_terms & (
        topic_terms | tag_terms | reasoning_terms | content_terms
    )

    score = (
        5 * len(query_terms & topic_terms)
        + 4 * len(query_terms & tag_terms)
        + 2 * len(query_terms & reasoning_terms)
        + len(query_terms & content_terms)
    )

    normalized_query = " ".join(query.casefold().split())
    topic_text = str(memory.get("topic", "")).casefold()
    content_text = str(memory.get("content", "")).casefold()
    if normalized_query and (
        normalized_query in topic_text or normalized_query in content_text
    ):
        score += 3

    return {
        "score": score,
        "matched_terms": sorted(matched_terms),
    }
