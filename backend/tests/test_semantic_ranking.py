import unittest
from datetime import datetime, timedelta, timezone

from memory.semantic_ranking import (
    cosine_similarity,
    rank_memory_candidates,
    recency_score,
)


class SemanticMemoryRankingTests(unittest.TestCase):
    def test_cosine_similarity(self):
        self.assertAlmostEqual(cosine_similarity([1, 0], [0.9, 0.1]), 0.9938837, places=6)
        self.assertEqual(cosine_similarity([1, 0], [0, 1]), 0.0)
        self.assertEqual(cosine_similarity([1], [1, 2]), 0.0)
        self.assertEqual(cosine_similarity([0, 0], [1, 0]), 0.0)

    def test_semantic_match_can_win_without_keyword_overlap(self):
        now = datetime.now(timezone.utc)
        memories = [
            {
                "id": "semantic",
                "topic": "Validation-window robustness",
                "content": "Short holdout windows exaggerated strategy profitability.",
                "tags": [],
                "embedding": [0.99, 0.10],
                "embedding_model": "test-model",
                "created_at": now,
            },
            {
                "id": "lexical",
                "topic": "Strategy results",
                "content": "The strategy results were summarized for the team.",
                "tags": [],
                "embedding": [0.20, 0.98],
                "embedding_model": "test-model",
                "created_at": now,
            },
        ]

        ranked, method = rank_memory_candidates(
            memories,
            query="Why were returns exaggerated outside the sample?",
            query_vector=[1.0, 0.0],
            embedding_model="test-model",
            now=now,
        )

        self.assertEqual(method, "semantic_hybrid_v1")
        self.assertEqual(ranked[0]["id"], "semantic")
        self.assertNotIn("embedding", ranked[0])
        self.assertIsNotNone(ranked[0]["semantic_similarity"])

    def test_keyword_only_legacy_memory_remains_searchable(self):
        now = datetime.now(timezone.utc)
        memories = [
            {
                "id": "legacy-match",
                "topic": "Momentum validation",
                "content": "Repeated backtesting overfit the momentum strategy.",
                "tags": ["backtesting"],
                "created_at": now,
            },
            {
                "id": "legacy-unrelated",
                "topic": "Office operations",
                "content": "Meeting notes and office supply decisions.",
                "tags": [],
                "created_at": now,
            },
        ]

        ranked, method = rank_memory_candidates(
            memories,
            query="momentum strategy backtesting",
            query_vector=[1.0, 0.0],
            embedding_model="test-model",
            now=now,
        )

        self.assertEqual(method, "keyword_fallback_v1")
        self.assertEqual([item["id"] for item in ranked], ["legacy-match"])

    def test_model_mismatch_does_not_compare_incompatible_vectors(self):
        now = datetime.now(timezone.utc)
        memories = [{
            "id": "old-model",
            "topic": "Point in time data",
            "content": "Use only data known at the decision timestamp.",
            "tags": [],
            "embedding": [1.0, 0.0],
            "embedding_model": "old-model",
            "created_at": now,
        }]

        ranked, method = rank_memory_candidates(
            memories,
            query="point in time data",
            query_vector=[1.0, 0.0],
            embedding_model="new-model",
            now=now,
        )

        self.assertEqual(method, "keyword_fallback_v1")
        self.assertEqual(ranked[0]["id"], "old-model")
        self.assertIsNone(ranked[0]["semantic_similarity"])

    def test_recency_has_180_day_half_life(self):
        now = datetime.now(timezone.utc)
        old = now - timedelta(days=180)
        self.assertAlmostEqual(recency_score(old, now=now), 0.5, places=5)

    def test_keyword_fallback_preserves_original_score_order(self):
        memories = [
            {
                "id": "broad",
                "topic": "Research notes",
                "content": "A note about market research.",
                "tags": [],
            },
            {
                "id": "exact",
                "topic": "Momentum strategy backtesting",
                "content": "Failed experiment on momentum strategy backtesting.",
                "tags": ["momentum", "backtesting"],
            },
        ]
        ranked, method = rank_memory_candidates(
            memories,
            query="momentum strategy backtesting",
            query_vector=None,
            embedding_model="test-model",
        )
        self.assertEqual(method, "keyword_v1")
        self.assertEqual(ranked[0]["id"], "exact")


if __name__ == "__main__":
    unittest.main()
