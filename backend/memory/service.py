from datetime import datetime, timezone
from typing import Optional

from pymongo import ASCENDING, DESCENDING

from database import db
from memory.ranking import score_memory
from models.research_memory import ResearchMemoryCreate, ResearchMemoryType


MEMORY_COLLECTION = "research_memories"
MAX_CANDIDATES_TO_RANK = 250


def _public_memory(document: dict) -> dict:
    """Convert MongoDB's ObjectId into a JSON-friendly id."""
    result = dict(document)
    object_id = result.pop("_id", None)
    if object_id is not None:
        result["id"] = str(object_id)
    return result


async def ensure_memory_indexes() -> None:
    """Create indexes used by researcher-scoped memory lookups."""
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


async def create_research_memory(payload: ResearchMemoryCreate) -> dict:
    """Persist one validated memory record."""
    await ensure_memory_indexes()
    record = payload.model_dump(exclude_none=True)
    record["created_at"] = datetime.now(timezone.utc)

    result = await db[MEMORY_COLLECTION].insert_one(record)
    record["_id"] = result.inserted_id
    return _public_memory(record)


async def list_research_memories(
    researcher_id: str,
    memory_type: Optional[ResearchMemoryType] = None,
    limit: int = 20,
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
    return [_public_memory(document) for document in documents]


async def retrieve_relevant_memories(
    researcher_id: str,
    query: str,
    memory_type: Optional[ResearchMemoryType] = None,
    top_k: int = 5,
) -> list[dict]:
    """
    Retrieve relevant memories using transparent lexical ranking.

    Candidates are restricted to the requested researcher/workspace before
    ranking. For small early-stage memory sets this avoids introducing a
    vector database or embedding dependency.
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

    ranked = []
    for document in documents:
        ranking = score_memory(document, query)
        if ranking["score"] <= 0:
            continue

        memory = _public_memory(document)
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
