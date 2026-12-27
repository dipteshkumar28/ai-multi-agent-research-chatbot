import unittest

from memory.ranking import score_memory, tokenize


class MemoryRankingTests(unittest.TestCase):
    def test_topic_matches_rank_more_strongly_than_body_matches(self):
        topic_match = {
            "topic": "Momentum strategy",
            "content": "A prior experiment was recorded.",
            "tags": [],
        }
        body_match = {
            "topic": "Experiment notes",
            "content": "The momentum strategy was evaluated.",
            "tags": [],
        }

        topic_score = score_memory(topic_match, "momentum strategy")["score"]
        body_score = score_memory(body_match, "momentum strategy")["score"]

        self.assertGreater(topic_score, body_score)

    def test_tags_contribute_to_relevance(self):
        memory = {
            "topic": "Experiment notes",
            "content": "A previous test.",
            "tags": ["look-ahead bias", "backtesting"],
        }

        result = score_memory(memory, "look-ahead bias")
        self.assertGreater(result["score"], 0)
        self.assertEqual(result["matched_terms"], ["bias", "look-ahead"])

    def test_unrelated_memory_has_zero_score(self):
        memory = {
            "topic": "Customer support",
            "content": "A support workflow decision.",
            "tags": ["operations"],
        }

        self.assertEqual(score_memory(memory, "momentum backtesting")["score"], 0)

    def test_tokenize_removes_common_words_and_short_terms(self):
        terms = tokenize("This is a test of AI research with RAG")
        self.assertIn("research", terms)
        self.assertIn("test", terms)
        self.assertNotIn("this", terms)
        self.assertNotIn("ai", terms)


if __tests__ := True:
    pass
