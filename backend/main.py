from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from typing import Optional
import asyncio
import json
from datetime import datetime
from bson import ObjectId

from database import db
from agents.orchestrator import ResearchOrchestrator

app = FastAPI(title="AI Research Assistant API", version="1.0.0")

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

class ChatMessage(BaseModel):
    session_id: str
    message: str

@app.get("/")
async def root():
    return {"message": "AI Research Assistant API", "status": "running"}

@app.post("/api/research/stream")
async def research_stream(request: ResearchRequest):
    """Stream research progress with agent updates."""
    orchestrator = ResearchOrchestrator()

    async def event_generator():
        try:
            # Create/get session
            session_id = request.session_id or str(ObjectId())
            
            # Save query to DB
            await db.sessions.update_one(
                {"_id": session_id},
                {
                    "$set": {"updated_at": datetime.utcnow()},
                    "$push": {
                        "messages": {
                            "role": "user",
                            "content": request.query,
                            "timestamp": datetime.utcnow()
                        }
                    },
                    "$setOnInsert": {
                        "_id": session_id,
                        "created_at": datetime.utcnow(),
                        "title": request.query[:60] + "..." if len(request.query) > 60 else request.query
                    }
                },
                upsert=True
            )

            yield f"data: {json.dumps({'type': 'session', 'session_id': session_id})}\n\n"

            async for update in orchestrator.run(request.query):
                yield f"data: {json.dumps(update)}\n\n"
                await asyncio.sleep(0)

            # Save final report
            final_report = orchestrator.get_final_report()
            if final_report:
                await db.sessions.update_one(
                    {"_id": session_id},
                    {
                        "$push": {
                            "messages": {
                                "role": "assistant",
                                "content": final_report,
                                "timestamp": datetime.utcnow()
                            }
                        }
                    }
                )

            yield f"data: {json.dumps({'type': 'done'})}\n\n"

        except Exception as e:
            yield f"data: {json.dumps({'type': 'error', 'message': str(e)})}\n\n"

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
    
    for s in sessions:
        s["id"] = str(s["_id"])
        del s["_id"]
    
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
        m for m in session.get("messages", [])
        if m["role"] == "assistant"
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
            "Content-Disposition": f"attachment; filename=research-report-{session_id[:8]}.pdf"
        }
    )

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000, reload=True)
