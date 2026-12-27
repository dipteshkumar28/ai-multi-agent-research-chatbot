import os
import unittest
from unittest.mock import patch

from memory.embeddings import (
    DEFAULT_EMBEDDING_DIMENSIONS,
    DEFAULT_EMBEDDING_MODEL,
    EmbeddingConfigurationError,
    embedding_dimensions,
    embedding_model_name,
    memory_embedding_text,
    query_embedding_text,
)


class MemoryEmbeddingPreparationTests(unittest.TestCase):
    def test_document_text_includes_topic_content_reasoning_and_tags(self):
        text = memory_embedding_text({
            "topic": "Validation robustness",
            "content": "A short holdout exaggerated performance.",
            "reasoning": "The same period was used during selection.",
            "tags": ["backtesting", "holdout"],
        })
        self.assertIn("title: Validation robustness", text)
        self.assertIn("A short holdout exaggerated performance.", text)
        self.assertIn("same period was used", text)
        self.assertIn("backtesting, holdout", text)

    def test_document_text_truncates_long_content(self):
        text = memory_embedding_text({
            "topic": "Long note",
            "content": "x" * 8000,
        })
        self.assertLessEqual(len(text), 6020)

    def test_query_text_is_trimmed(self):
        self.assertEqual(query_embedding_text("  test query  "), "test query")

    def test_default_embedding_model_and_dimensions(self):
        with patch.dict(os.environ, {}, clear=True):
            self.assertEqual(embedding_model_name(), DEFAULT_EMBEDDING_MODEL)
            self.assertEqual(embedding_dimensions(), DEFAULT_EMBEDDING_DIMENSIONS)

    def test_only_supported_dimensions_are_allowed(self):
        for dimensions in ("768", "1536", "3072"):
            with self.subTest(dimensions=dimensions):
                with patch.dict(os.environ, {"GEMINI_EMBEDDING_DIMENSIONS": dimensions}):
                    self.assertEqual(embedding_dimensions(), int(dimensions))

        with patch.dict(os.environ, {"GEMINI_EMBEDDING_DIMENSIONS": "512"}):
            with self.assertRaises(EmbeddingConfigurationError):
                embedding_dimensions()


if __name__ == "__main__":
    unittest.main()
