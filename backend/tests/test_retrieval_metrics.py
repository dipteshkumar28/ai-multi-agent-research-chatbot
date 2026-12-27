import unittest

from evaluation.metrics import (
    evaluate_ranked_queries,
    ndcg_at_k,
    recall_at_k,
    reciprocal_rank_at_k,
)


class RetrievalMetricTests(unittest.TestCase):
    def test_recall_at_k(self):
        self.assertEqual(
            recall_at_k(["a", "b", "c"], ["b", "c", "d"], 2),
            1 / 3,
        )

    def test_reciprocal_rank_at_k(self):
        self.assertEqual(
            reciprocal_rank_at_k(["wrong", "target", "other"], ["target"], 3),
            0.5,
        )
        self.assertEqual(reciprocal_rank_at_k(["wrong"], ["target"], 1), 0.0)

    def test_ndcg_at_k(self):
        self.assertAlmostEqual(ndcg_at_k(["a", "b", "c"], ["b", "a"], 3), 1.0)
        self.assertEqual(ndcg_at_k(["wrong"], ["target"], 1), 0.0)

    def test_macro_metrics(self):
        metrics = evaluate_ranked_queries(
            ranked_query_ids=[["a", "b"], ["x", "y"]],
            relevant_query_ids=[["a"], ["y"]],
            k=2,
        )
        self.assertEqual(metrics["recall_at_k"], 1.0)
        self.assertEqual(metrics["mrr_at_k"], 0.75)
        self.assertEqual(metrics["ndcg_at_k"], 0.815465)

    def test_mismatched_query_counts_raise(self):
        with self.assertRaises(ValueError):
            evaluate_ranked_queries([["a"]], [], k=3)


if __name__ == "__main__":
    unittest.main()
