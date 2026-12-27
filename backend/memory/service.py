from datetime import datetime, timezone
import logging
from typing import Optional

from bson import ObjectId
from pymongo import ASCENDING, DESCENDING

from database import db
from memory.embeddings import (
    embed_memory_documents,
    embed_memory_query,
    embedding_dimensions,
    embedding_model_name,
)
from memory.semantic_ranking import rank_memory_candidates
from models.research_memory import (
    ResearchMemoryCreate,
    ResearchMemoryType,
    ResearchMemoryUpdate,
)


logger = logging.getLogger(__name__)

MEMORY_COLLECTION = "research_memories"
DOCUMENT_COLLECTION = "research_documents"
MAX_CANDIDATES_TO_RANK = 250
DEFAULT_REINDEX_BATCH = 100


def _public_document(document: dict | None) -> dict | None:
    """Convert MongoDB ObjectId values and hide private vector payloads."""
    if document is None:
        return None
    result = dict(document)
    object_id = result.pop("_id", None)
    result.pop("embedding", None)
    if object_id is not None:
        result["id"] = str(object_id)
    return result


def _object_id(value: str) -> ObjectId | None:
    try:
        return ObjectId(value)
    except Exception:
        return None


def _memory_payload_dict(payload: ResearchMemoryCreate) -> dict:
    return payload.model_dump(exclude_none=True)


async def _embed_or_fallback(records: list[dict]) -> list[list[float] | None]:
    """Attempt semantic indexing without making memory writes depend on the API."""
    try:
        return await embed_memory_documents(records)
    except Exception as exc:
        # Keep the workflow usable when the embedding key/quota/service is unavailable.
        logger.warning(
            "Semantic memory indexing unavailable; saving keyword-only records: %s",
            type(exc).__name__,
        )
        return [None for _ in records]


def _apply_embedding_fields(
    record: dict,
    vector: list[float] | None,
) -> None:
    if vector is None:
        record["embedding_status"] = "keyword_only"
        record["embedding_model"] = None
        record["embedding_dimensions"] = None
        record.pop("embedding", None)
        return

    record["embedding"] = vector
    record["embedding_status"] = "indexed"
    record["embedding_model"] = embedding_model_name()
    record["embedding_dimensions"] = embedding_dimensions()
    record["embedded_at"] = datetime.now(timezone.utc)


async def ensure_memory_indexes() -> None:
    """Create indexes used by researcher-scoped memory and document lookups."""
    collection = db[MEMORY_COLLECTION]
    await collection.create_index(
        [("researcher_id", ASCENDING), ("created_at", DESCENDING)],
        name="researcher_created_at",
    )
    await collection.create_index(
        [
            ("researcher_id", ASCENDING),
            ("memory_type", ASCENDING),
            ("created_at", DESCENDING),
        ],
        name="researcher_type_created_at",
    )
    await collection.create_index(
        [("document_id", ASCENDING)],
        name="memory_document_id",
    )
    await collection.create_index(
        [("researcher_id", ASCENDING), ("embedding_model", ASCENDING)],
        name="researcher_embedding_model",
    )
    await db[DOCUMENT_COLLECTION].create_index(
        [("researcher_id", ASCENDING), ("created_at", DESCENDING)],
        name="document_researcher_created_at",
    )
    await db[DOCUMENT_COLLECTION].create_index(
        [("researcher_id", ASCENDING), ("sha256", ASCENDING)],
        unique=True,
        name="unique_researcher_document_hash",
    )


async def create_research_memory(payload: ResearchMemoryCreate) -> dict:
    """Persist a memory with a semantic vector when the embedding service is available."""
    await ensure_memory_indexes()
    record = _memory_payload_dict(payload)
    record["created_at"] = datetime.now(timezone.utc)

    vectors = await _embed_or_fallback([record])
    _apply_embedding_fields(record, vectors[0])

    result = await db[MEMORY_COLLECTION].insert_one(record)
    record["_id"] = result.inserted_id
    return _public_document(record)


async def create_research_memories_batch(
    payloads: list[ResearchMemoryCreate],
    document_id: str,
) -> list[dict]:
    """Persist extracted memories and create their vectors in a single embedding batch."""
    if not payloads:
        return []

    await ensure_memory_indexes()
    now = datetime.now(timezone.utc)
    records = []
    for payload in payloads:
        record = _memory_payload_dict(payload)
        record["document_id"] = document_id
        record["created_at"] = now
        records.append(record)

    vectors = await _embed_or_fallback(records)
    for record, vector in zip(records, vectors):
        _apply_embedding_fields(record, vector)

    result = await db[MEMORY_COLLECTION].insert_many(records)
    for record, object_id in zip(records, result.inserted_ids):
        record["_id"] = object_id
    return [_public_document(record) for record in records]


async def list_research_memories(
    researcher_id: str,
    memory_type: Optional[ResearchMemoryType] = None,
    limit: int = 50,
) -> list[dict]:
    """List the newest memories belonging to one researcher/workspace."""
    filters = {"researcher_id": researcher_id}
    if memory_type:
        filters["memory_type"] = memory_type

    cursor = (
        db[MEMORY_COLLECTION]
        .find(filters)
        .sort("created_at", DESCENDING)
        .limit(limit)
    )
    documents = await cursor.to_list(length=limit)
    return [_public_document(document) for document in documents]


async def retrieve_relevant_memories(
    researcher_id: str,
    query: str,
    memory_type: Optional[ResearchMemoryType] = None,
    top_k: int = 5,
) -> list[dict]:
    """
    Retrieve memories with semantic similarity, lexical overlap, and recency.

    Query embedding failures fall back to the original explainable keyword
    ranking. Old or non-indexed memories remain discoverable by lexical terms.
    """
    filters = {"researcher_id": researcher_id}
    if memory_type:
        filters["memory_type"] = memory_type

    cursor = (
        db[MEMORY_COLLECTION]
        .find(filters)
        .sort("created_at", DESCENDING)
        .limit(MAX_CANDIDATES_TO_RANK)
    )
    documents = await cursor.to_list(length=MAX_CANDIDATES_TO_RANK)
    if not documents:
        return []

    query_vector = None
    try:
        query_vector = await embed_memory_query(query)
    except Exception as exc:
        logger.warning(
            "Semantic query embedding unavailable; using keyword retrieval: %s",
            type(exc).__name__,
        )

    ranked, retrieval_method = rank_memory_candidates(
        memories=documents,
        query=query,
        query_vector=query_vector,
        embedding_model=embedding_model_name(),
    )

    results = []
    for item in ranked[:top_k]:
        item = _public_document(item)
        item["retrieval_method"] = retrieval_method
        results.append(item)
    return results


async def update_research_memory(
    memory_id: str,
    payload: ResearchMemoryUpdate,
) -> dict | None:
    """Update a memory and refresh its embedding when searchable text changes."""
    object_id = _object_id(memory_id)
    if object_id is None:
        return None

    existing = await db[MEMORY_COLLECTION].find_one({
        "_id": object_id,
        "researcher_id": payload.researcher_id,
    })
    if existing is None:
        return None

    updates = payload.model_dump(
        exclude={"researcher_id"},
        exclude_none=True,
    )
    if not updates:
        return _public_document(existing)

    searchable_fields = {"topic", "content", "reasoning", "tags"}
    if searchable_fields.intersection(updates):
        new_record = {**existing, **updates}
        vectors = await _embed_or_fallback([new_record])
        vector = vectors[0]
        if vector is None:
            updates["embedding_status"] = "keyword_only"
            updates["embedding_model"] = None
            updates["embedding_dimensions"] = None
            update_operation = {
                "$set": {
                    **updates,
                    "updated_at": datetime.now(timezone.utc),
                },
                "$unset": {"embedding": "", "embedded_at": ""},
            }
        else:
            updates["embedding"] = vector
            updates["embedding_status"] = "indexed"
            updates["embedding_model"] = embedding_model_name()
            updates["embedding_dimensions"] = embedding_dimensions()
            updates["embedded_at"] = datetime.now(timezone.utc)
            update_operation = {
                "$set": {
                    **updates,
                    "updated_at": datetime.now(timezone.utc),
                }
            }
    else:
        update_operation = {
            "$set": {
                **updates,
                "updated_at": datetime.now(timezone.utc),
            }
        }

    await db[MEMORY_COLLECTION].update_one(
        {"_id": object_id, "researcher_id": payload.researcher_id},
        update_operation,
    )
    return await get_research_memory(memory_id, payload.researcher_id)


async def reindex_research_memories(
    researcher_id: str,
    limit: int = DEFAULT_REINDEX_BATCH,
) -> dict:
    """Generate or refresh embeddings for older/keyword-only memories."""
    model = embedding_model_name()
    cursor = (
        db[MEMORY_COLLECTION]
        .find({
            "researcher_id": researcher_id,
            "$or": [
                {"embedding_model": {"$ne": model}},
                {"embedding_dimensions": {"$ne": embedding_dimensions()}},
                {"embedding": {"$exists": False}},
            ],
        })
        .sort("created_at", ASCENDING)
        .limit(limit)
    )
    documents = await cursor.to_list(length=limit)
    if not documents:
        return {"indexed": 0, "remaining_hint": False, "model": model}

    vectors = await embed_memory_documents(documents)
    now = datetime.now(timezone.utc)

    for document, vector in zip(documents, vectors):
        await db[MEMORY_COLLECTION].update_one(
            {
                "_id": document["_id"],
                "researcher_id": researcher_id,
            },
            {
                "$set": {
                    "embedding": vector,
                    "embedding_status": "indexed",
                    "embedding_model": model,
                    "embedding_dimensions": len(vector),
                    "embedded_at": now,
                }
            },
        )

    remaining = await db[MEMORY_COLLECTION].find_one({
        "researcher_id": researcher_id,
        "$or": [
            {"embedding_model": {"$ne": model}},
            {"embedding_dimensions": {"$ne": embedding_dimensions()}},
            {"embedding": {"$exists": False}},
        ],
    })
    return {
        "indexed": len(vectors),
        "remaining_hint": remaining is not None,
        "model": model,
    }


async def get_research_memory(memory_id: str, researcher_id: str) -> dict | None:
    object_id = _object_id(memory_id)
    if object_id is None:
        return None
    document = await db[MEMORY_COLLECTION].find_one(
        {"_id": object_id, "researcher_id": researcher_id}
    )
    return _public_document(document)


async def delete_research_memory(memory_id: str, researcher_id: str) -> bool:
    object_id = _object_id(memory_id)
    if object_id is None:
        return False
    result = await db[MEMORY_COLLECTION].delete_one(
        {"_id": object_id, "researcher_id": researcher_id}
    )
    return result.deleted_count > 0


async def list_research_documents(researcher_id: str, limit: int = 50) -> list[dict]:
    """List ingested source-document metadata without exposing extracted raw text."""
    cursor = (
        db[DOCUMENT_COLLECTION]
        .find({"researcher_id": researcher_id})
        .sort("created_at", DESCENDING)
        .limit(limit)
    )
    documents = await cursor.to_list(length=limit)
    return [_public_document(document) for document in documents]


async def delete_research_document(document_id: str, researcher_id: str) -> bool:
    """Delete one source record and all memories extracted from that document."""
    object_id = _object_id(document_id)
    if object_id is None:
        return False

    result = await db[DOCUMENT_COLLECTION].delete_one(
        {"_id": object_id, "researcher_id": researcher_id}
    )
    if result.deleted_count == 0:
        return False

    await db[MEMORY_COLLECTION].delete_many(
        {"document_id": document_id, "researcher_id": researcher_id}
    )
    return True
