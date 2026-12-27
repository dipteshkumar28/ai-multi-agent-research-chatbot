from datetime import datetime, timezone
from typing import Optional

from bson import ObjectId
from pymongo import ASCENDING, DESCENDING

from database import db
from memory.ranking import score_memory
from models.research_memory import (
    ResearchMemoryCreate,
    ResearchMemoryType,
    ResearchMemoryUpdate,
)


MEMORY_COLLECTION = "research_memories"
DOCUMENT_COLLECTION = "research_documents"
MAX_CANDIDATES_TO_RANK = 250


def _public_document(document: dict | None) -> dict | None:
    """Convert MongoDB ObjectId values to JSON-friendly strings."""
    if document is None:
        return None
    result = dict(document)
    object_id = result.pop("_id", None)
    if object_id is not None:
        result["id"] = str(object_id)
    return result


def _object_id(value: str) -> ObjectId | None:
    try:
        return ObjectId(value)
    except Exception:
        return None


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
    """Persist one validated memory record."""
    await ensure_memory_indexes()
    record = payload.model_dump(exclude_none=True)
    record["created_at"] = datetime.now(timezone.utc)

    result = await db[MEMORY_COLLECTION].insert_one(record)
    record["_id"] = result.inserted_id
    return _public_document(record)


async def create_research_memories_batch(
    payloads: list[ResearchMemoryCreate],
    document_id: str,
) -> list[dict]:
    """Persist validated extracted memories and link them to their source document."""
    if not payloads:
        return []

    await ensure_memory_indexes()
    now = datetime.now(timezone.utc)
    records = []
    for payload in payloads:
        record = payload.model_dump(exclude_none=True)
        record["document_id"] = document_id
        record["created_at"] = now
        records.append(record)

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
    """Retrieve relevant memories using transparent lexical ranking."""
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

    ranked = []
    for document in documents:
        ranking = score_memory(document, query)
        if ranking["score"] <= 0:
            continue

        memory = _public_document(document)
        memory["relevance_score"] = ranking["score"]
        memory["matched_terms"] = ranking["matched_terms"]
        ranked.append(memory)

    ranked.sort(
        key=lambda item: (
            item["relevance_score"],
            str(item.get("created_at", "")),
        ),
        reverse=True,
    )
    return ranked[:top_k]


async def update_research_memory(
    memory_id: str,
    payload: ResearchMemoryUpdate,
) -> dict | None:
    """Update an existing memory only within the supplied researcher workspace."""
    object_id = _object_id(memory_id)
    if object_id is None:
        return None

    updates = payload.model_dump(
        exclude={"researcher_id"},
        exclude_none=True,
    )
    if not updates:
        return await get_research_memory(memory_id, payload.researcher_id)

    updates["updated_at"] = datetime.now(timezone.utc)
    await db[MEMORY_COLLECTION].update_one(
        {"_id": object_id, "researcher_id": payload.researcher_id},
        {"$set": updates},
    )
    return await get_research_memory(memory_id, payload.researcher_id)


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
