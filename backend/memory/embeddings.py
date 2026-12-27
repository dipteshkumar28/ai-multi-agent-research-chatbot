from __future__ import annotations

import asyncio
import math
import os
from typing import Iterable


DEFAULT_EMBEDDING_MODEL = "gemini-embedding-001"
DEFAULT_EMBEDDING_DIMENSIONS = 768
MAX_EMBEDDING_BATCH = 250


class EmbeddingConfigurationError(RuntimeError):
    """Embedding configuration is missing or invalid."""


def embedding_model_name() -> str:
    # This implementation batches multiple strings into one response, which is
    # supported by the text-only Gemini Embedding 001 model.
    return DEFAULT_EMBEDDING_MODEL


def embedding_dimensions() -> int:
    raw_value = os.getenv(
        "GEMINI_EMBEDDING_DIMENSIONS",
        str(DEFAULT_EMBEDDING_DIMENSIONS),
    )
    try:
        dimensions = int(raw_value)
    except ValueError as exc:
        raise EmbeddingConfigurationError(
            "GEMINI_EMBEDDING_DIMENSIONS must be an integer."
        ) from exc

    if dimensions not in {768, 1536, 3072}:
        raise EmbeddingConfigurationError(
            "Embedding dimensions must be 768, 1536, or 3072."
        )
    return dimensions


def memory_embedding_text(memory: dict) -> str:
    """Prepare a compact, stable text representation for a memory record."""
    title = str(memory.get("topic") or "none").strip()
    content = str(memory.get("content") or "").strip()
    reasoning = str(memory.get("reasoning") or "").strip()
    tags = ", ".join(str(tag) for tag in (memory.get("tags") or []))

    sections = [f"title: {title}", f"text: {content}"]
    if reasoning:
        sections.append(f"reasoning: {reasoning}")
    if tags:
        sections.append(f"tags: {tags}")
    # Keep the complete input bounded below the model's text-token limit.
    return " | ".join(sections)[:6000]


def query_embedding_text(query: str) -> str:
    """Format a query for asymmetric retrieval with Gemini Embedding 001."""
    return query.strip()


def _embed_texts_sync(
    texts: list[str],
    task_type: str,
    api_key: str,
    model: str,
    dimensions: int,
) -> list[list[float]]:
    from google import genai
    from google.genai import types

    client = genai.Client(api_key=api_key)
    try:
        response = client.models.embed_content(
            model=model,
            contents=texts,
            config=types.EmbedContentConfig(
                task_type=task_type,
                output_dimensionality=dimensions,
            ),
        )
        embeddings = response.embeddings or []
        if len(embeddings) != len(texts):
            raise RuntimeError(
                f"Expected {len(texts)} embeddings, received {len(embeddings)}."
            )

        vectors = []
        for item in embeddings:
            values = list(item.values or [])
            if len(values) != dimensions:
                raise RuntimeError(
                    f"Expected {dimensions}-dimensional vector, received {len(values)}."
                )
            vector = [float(value) for value in values]
            if not all(math.isfinite(value) for value in vector):
                raise RuntimeError("Embedding response contained non-finite values.")
            vectors.append(vector)
        return vectors
    finally:
        client.close()


async def embed_texts(
    texts: Iterable[str],
    task_type: str,
) -> list[list[float]]:
    """
    Generate vectors using the official Google Gen AI SDK.

    The sync SDK call is run in a worker thread so embedding requests do not
    block FastAPI's async event loop. The 001 text model returns one vector
    per input string, so document memories can be embedded in a single batch.
    """
    normalized_texts = [str(text).strip() for text in texts]
    if not normalized_texts:
        return []
    if any(not text for text in normalized_texts):
        raise ValueError("Embedding inputs cannot be blank.")
    if len(normalized_texts) > MAX_EMBEDDING_BATCH:
        raise ValueError(
            f"Embedding batches cannot exceed {MAX_EMBEDDING_BATCH} inputs."
        )

    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        raise EmbeddingConfigurationError(
            "GEMINI_API_KEY is required for semantic memory retrieval."
        )

    return await asyncio.to_thread(
        _embed_texts_sync,
        normalized_texts,
        task_type,
        api_key,
        embedding_model_name(),
        embedding_dimensions(),
    )


async def embed_memory_documents(memories: list[dict]) -> list[list[float]]:
    """Embed memory records using the retrieval-document task type."""
    texts = [memory_embedding_text(memory) for memory in memories]
    return await embed_texts(texts, task_type="RETRIEVAL_DOCUMENT")


async def embed_memory_query(query: str) -> list[float]:
    """Embed one search query using the retrieval-query task type."""
    vectors = await embed_texts(
        [query_embedding_text(query)],
        task_type="RETRIEVAL_QUERY",
    )
    return vectors[0]
