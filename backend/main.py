from datetime import datetime, timezone
from typing import Optional
import asyncio
import json

from bson import ObjectId
from fastapi import FastAPI, File, Form, HTTPException, Query, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

from agents.orchestrator import ResearchOrchestrator
from database import db
from memory.service import (
    create_research_memory,
    delete_research_document,
    delete_research_memory,
    list_research_documents,
    list_research_memories,
    retrieve_relevant_memories,
    reindex_research_memories,
    update_research_memory,
)
from models.research_memory import (
    ResearchMemoryCreate,
    ResearchMemorySearchRequest,
    ResearchMemoryType,
    ResearchMemoryUpdate,
    ResearchMemoryReindexRequest,
)


app = FastAPI(
    title="AI Research Assistant API",
    version="1.2.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class ResearchRequest(BaseModel):
    query: str
    session_id: Optional[str] = None
    # Prototype identifier only. Add authentication/authorization before
    # exposing researcher-specific data to multiple users.
    researcher_id: Optional[str] = Field(default=None, max_length=120)


class ChatMessage(BaseModel):
    session_id: str
    message: str


@app.get("/")
async def root():
    return {"message": "AI Research Assistant API", "status": "running"}


@app.post("/api/memory", status_code=201)
async def add_memory(payload: ResearchMemoryCreate):
    """
    Add one structured researcher-memory record.

    IMPORTANT: researcher_id is not an authorization boundary yet. This
    endpoint is intended for local/demo use until authentication is added.
    """
    try:
        memory = await create_research_memory(payload)
        return {"memory": memory}
    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail="Unable to save research memory.",
        ) from exc


@app.get("/api/memory/{researcher_id}")
async def get_memories(
    researcher_id: str,
    memory_type: Optional[ResearchMemoryType] = Query(default=None),
    limit: int = Query(default=20, ge=1, le=100),
):
    """List recent memories for a researcher/workspace identifier."""
    try:
        memories = await list_research_memories(
            researcher_id=researcher_id,
            memory_type=memory_type,
            limit=limit,
        )
        return {"memories": memories}
    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail="Unable to retrieve research memories.",
        ) from exc


@app.put("/api/memory/item/{memory_id}")
async def edit_memory(memory_id: str, payload: ResearchMemoryUpdate):
    """Edit a memory within its researcher workspace."""
    updated = await update_research_memory(memory_id, payload)
    if not updated:
        raise HTTPException(status_code=404, detail="Research memory not found")
    return {"memory": updated}


@app.delete("/api/memory/item/{memory_id}")
async def remove_memory(memory_id: str, researcher_id: str = Query(..., min_length=1, max_length=120)):
    """Delete one memory within its researcher workspace."""
    deleted = await delete_research_memory(memory_id, researcher_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Research memory not found")
    return {"deleted": True}


@app.post("/api/memory/ingest", status_code=201)
async def ingest_memory_document(
    researcher_id: str = Form(..., min_length=1, max_length=120),
    file: UploadFile = File(...),
):
    """Extract and store validated research memories from a PDF, TXT, or Markdown file."""
    from memory.ingestion import (
        MAX_UPLOAD_BYTES,
        DocumentIngestionError,
        DuplicateDocumentError,
        ingest_research_document,
    )

    raw_bytes = await file.read(MAX_UPLOAD_BYTES + 1)
    if len(raw_bytes) > MAX_UPLOAD_BYTES:
        raise HTTPException(status_code=413, detail="Files must be 10 MB or smaller.")

    try:
        result = await ingest_research_document(
            researcher_id=researcher_id.strip(),
            filename=file.filename or "uploaded-document",
            raw_bytes=raw_bytes,
            content_type=file.content_type,
        )
        return result
    except DuplicateDocumentError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except DocumentIngestionError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail="Document ingestion failed. Check backend logs.",
        ) from exc


@app.get("/api/memory/documents/{researcher_id}")
async def get_memory_documents(
    researcher_id: str,
    limit: int = Query(default=50, ge=1, le=100),
):
    """List uploaded source-document metadata for a researcher workspace."""
    documents = await list_research_documents(researcher_id, limit=limit)
    return {"documents": documents}


@app.delete("/api/memory/documents/item/{document_id}")
async def remove_memory_document(
    document_id: str,
    researcher_id: str = Query(..., min_length=1, max_length=120),
):
    """Delete an uploaded document and all memories extracted from it."""
    deleted = await delete_research_document(document_id, researcher_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Source document not found")
    return {"deleted": True}


@app.post("/api/memory/reindex")
async def reindex_memories(request: ResearchMemoryReindexRequest):
    """Generate semantic vectors for memories that are not indexed with the current model."""
    try:
        result = await reindex_research_memories(
            researcher_id=request.researcher_id,
            limit=request.limit,
        )
        return result
    except Exception as exc:
        raise HTTPException(
            status_code=503,
            detail=(
                "Semantic indexing is unavailable. Check GEMINI_API_KEY, "
                "embedding model access, and provider quotas."
            ),
        ) from exc


@app.post("/api/memory/search")
async def search_memories(request: ResearchMemorySearchRequest):
    """Retrieve relevant memories with transparent lexical relevance scores."""
    try:
        memories = await retrieve_relevant_memories(
            researcher_id=request.researcher_id,
            query=request.query,
            memory_type=request.memory_type,
            top_k=request.top_k,
        )
        return {
            "researcher_id": request.researcher_id,
            "query": request.query,
            "retrieval_method": (
                memories[0].get("retrieval_method", "no_matches")
                if memories else "no_matches"
            ),
            "memories": memories,
        }
    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail="Unable to search research memories.",
        ) from exc


@app.post("/api/research/stream")
async def research_stream(request: ResearchRequest):
    """Stream research progress, optionally preloading researcher memories."""
    orchestrator = ResearchOrchestrator()

    async def event_generator():
        try:
            session_id = request.session_id or str(ObjectId())

            session_updates = {"updated_at": datetime.now(timezone.utc)}
            if request.researcher_id:
                session_updates["researcher_id"] = request.researcher_id

            await db.sessions.update_one(
                {"_id": session_id},
                {
                    "$set": session_updates,
                    "$push": {
                        "messages": {
                            "role": "user",
                            "content": request.query,
                            "timestamp": datetime.now(timezone.utc)
                        }
                    },
                    "$setOnInsert": {
                        "_id": session_id,
                        "created_at": datetime.now(timezone.utc),
                        "title": (
                            request.query[:60] + "..."
                            if len(request.query) > 60
                            else request.query
                        )
                    }
                },
                upsert=True
            )

            yield f"data: {json.dumps({'type': 'session', 'session_id': session_id})}\n\n"

            async for update in orchestrator.run(
                request.query,
                researcher_id=request.researcher_id,
            ):
                yield f"data: {json.dumps(update, default=str)}\n\n"
                await asyncio.sleep(0)

            final_report = orchestrator.get_final_report()
            if final_report:
                await db.sessions.update_one(
                    {"_id": session_id},
                    {
                        "$push": {
                            "messages": {
                                "role": "assistant",
                                "content": final_report,
                                "timestamp": datetime.now(timezone.utc)
                            }
                        },
                        "$set": {
                            "updated_at": datetime.now(timezone.utc),
                            "research_challenges": orchestrator.get_research_challenges(),
                        }
                    }
                )

            yield f"data: {json.dumps({'type': 'done'})}\n\n"

        except Exception:
            # Avoid returning internal exception details to the client.
            yield (
                "data: "
                + json.dumps({
                    "type": "error",
                    "message": "Research could not be completed. Check backend logs."
                })
                + "\n\n"
            )

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no"
        }
    )


@app.get("/api/sessions")
async def get_sessions():
    """Get all research sessions."""
    sessions = await db.sessions.find(
        {}, {"messages": 0}
    ).sort("updated_at", -1).limit(20).to_list(20)

    for session in sessions:
        session["id"] = str(session["_id"])
        del session["_id"]

    return {"sessions": sessions}


@app.get("/api/sessions/{session_id}")
async def get_session(session_id: str):
    """Get a specific session with messages."""
    session = await db.sessions.find_one({"_id": session_id})
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")

    session["id"] = str(session["_id"])
    del session["_id"]
    return session


@app.delete("/api/sessions/{session_id}")
async def delete_session(session_id: str):
    """Delete a session."""
    await db.sessions.delete_one({"_id": session_id})
    return {"message": "Session deleted"}


@app.post("/api/export/pdf/{session_id}")
async def export_pdf(session_id: str):
    """Export session report as PDF."""
    from utils.pdf_generator import generate_pdf

    session = await db.sessions.find_one({"_id": session_id})
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")

    assistant_messages = [
        message for message in session.get("messages", [])
        if message["role"] == "assistant"
    ]

    if not assistant_messages:
        raise HTTPException(status_code=400, detail="No report to export")

    pdf_bytes = generate_pdf(
        title=session.get("title", "Research Report"),
        content=assistant_messages[-1]["content"]
    )

    return StreamingResponse(
        iter([pdf_bytes]),
        media_type="application/pdf",
        headers={
            "Content-Disposition": (
                f"attachment; filename=research-report-{session_id[:8]}.pdf"
            )
        }
    )


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000, reload=True)
