from datetime import datetime, timezone
from typing import Optional
import asyncio, json, os
from bson import ObjectId
from fastapi import Depends, FastAPI, File, Form, HTTPException, Query, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field
from agents.orchestrator import ResearchOrchestrator
from auth import current_user, issue_token, login_user, public_user, register_user, workspace_scope
from database import db
from memory.service import create_research_memory, delete_research_document, delete_research_memory, list_research_documents, list_research_memories, retrieve_relevant_memories, reindex_research_memories, update_research_memory
from models.auth import LoginRequest, RegisterRequest
from models.research_memory import ResearchMemoryCreate, ResearchMemorySearchRequest, ResearchMemoryType, ResearchMemoryUpdate, ResearchMemoryReindexRequest

app=FastAPI(title="AI Research Assistant API",version="1.3.0")
origins=[x.strip() for x in os.getenv("CORS_ORIGINS","http://localhost:3000").split(",") if x.strip()]
app.add_middleware(CORSMiddleware,allow_origins=origins,allow_credentials=False,allow_methods=["GET","POST","PUT","DELETE","OPTIONS"],allow_headers=["Authorization","Content-Type"])

class ResearchRequest(BaseModel):
 query:str
 session_id:Optional[str]=None
 researcher_id:Optional[str]=Field(default=None,max_length=120)

def _public_workspace(doc, label):
 if doc is None:return None
 item=dict(doc)
 if "researcher_id" in item:item["researcher_id"]=label
 return item
def _public_session(doc):
 item=dict(doc);item.pop("user_id",None);item.pop("researcher_id",None);item["id"]=str(item.pop("_id"));return item
def _auth_response(user):
 return {"access_token":issue_token(user["id"]),"token_type":"bearer","expires_in":int(os.getenv("JWT_ACCESS_TOKEN_EXPIRE_MINUTES","60"))*60,"user":user}

@app.get("/")
async def root():return {"message":"AI Research Assistant API","status":"running"}
@app.post("/api/auth/register",status_code=201)
async def register(payload:RegisterRequest):
 user=await register_user(payload.email,payload.password,payload.display_name);return _auth_response(user)
@app.post("/api/auth/login")
async def login(payload:LoginRequest):
 user=await login_user(payload.email,payload.password);return _auth_response(user)
@app.get("/api/auth/me")
async def me(user:dict=Depends(current_user)):return {"user":user}

@app.post("/api/memory",status_code=201)
async def add_memory(payload:ResearchMemoryCreate,user:dict=Depends(current_user)):
 scope=workspace_scope(user["id"],payload.researcher_id)
 try:
  result=await create_research_memory(payload.model_copy(update={"researcher_id":scope}));return {"memory":_public_workspace(result,payload.researcher_id)}
 except Exception as exc:raise HTTPException(500,"Unable to save research memory.") from exc
@app.get("/api/memory/{researcher_id}")
async def get_memories(researcher_id:str,memory_type:Optional[ResearchMemoryType]=Query(default=None),limit:int=Query(default=20,ge=1,le=100),user:dict=Depends(current_user)):
 rows=await list_research_memories(workspace_scope(user["id"],researcher_id),memory_type,limit);return {"memories":[_public_workspace(x,researcher_id) for x in rows]}
@app.put("/api/memory/item/{memory_id}")
async def edit_memory(memory_id:str,payload:ResearchMemoryUpdate,user:dict=Depends(current_user)):
 scope=workspace_scope(user["id"],payload.researcher_id)
 row=await update_research_memory(memory_id,payload.model_copy(update={"researcher_id":scope}))
 if not row:raise HTTPException(404,"Research memory not found")
 return {"memory":_public_workspace(row,payload.researcher_id)}
@app.delete("/api/memory/item/{memory_id}")
async def remove_memory(memory_id:str,researcher_id:str=Query(...,min_length=1,max_length=120),user:dict=Depends(current_user)):
 if not await delete_research_memory(memory_id,workspace_scope(user["id"],researcher_id)):raise HTTPException(404,"Research memory not found")
 return {"deleted":True}
@app.post("/api/memory/ingest",status_code=201)
async def ingest_memory_document(researcher_id:str=Form(...,min_length=1,max_length=120),file:UploadFile=File(...),user:dict=Depends(current_user)):
 from memory.ingestion import MAX_UPLOAD_BYTES,DocumentIngestionError,DuplicateDocumentError,ingest_research_document
 raw=await file.read(MAX_UPLOAD_BYTES+1)
 if len(raw)>MAX_UPLOAD_BYTES:raise HTTPException(413,"Files must be 10 MB or smaller.")
 try:
  result=await ingest_research_document(workspace_scope(user["id"],researcher_id),file.filename or "uploaded-document",raw,file.content_type)
  if result.get("document"):result["document"]=_public_workspace(result["document"],researcher_id)
  return result
 except DuplicateDocumentError as exc:raise HTTPException(409,str(exc)) from exc
 except DocumentIngestionError as exc:raise HTTPException(422,str(exc)) from exc
 except Exception as exc:raise HTTPException(500,"Document ingestion failed. Check backend logs.") from exc
@app.get("/api/memory/documents/{researcher_id}")
async def get_documents(researcher_id:str,limit:int=Query(default=50,ge=1,le=100),user:dict=Depends(current_user)):
 rows=await list_research_documents(workspace_scope(user["id"],researcher_id),limit);return {"documents":[_public_workspace(x,researcher_id) for x in rows]}
@app.delete("/api/memory/documents/item/{document_id}")
async def remove_document(document_id:str,researcher_id:str=Query(...,min_length=1,max_length=120),user:dict=Depends(current_user)):
 if not await delete_research_document(document_id,workspace_scope(user["id"],researcher_id)):raise HTTPException(404,"Source document not found")
 return {"deleted":True}
@app.post("/api/memory/reindex")
async def reindex(request:ResearchMemoryReindexRequest,user:dict=Depends(current_user)):
 try:return await reindex_research_memories(workspace_scope(user["id"],request.researcher_id),request.limit)
 except Exception as exc:raise HTTPException(503,"Semantic indexing is unavailable. Check GEMINI_API_KEY and provider quotas.") from exc
@app.post("/api/memory/search")
async def search(request:ResearchMemorySearchRequest,user:dict=Depends(current_user)):
 try:
  rows=await retrieve_relevant_memories(workspace_scope(user["id"],request.researcher_id),request.query,request.memory_type,request.top_k)
  return {"researcher_id":request.researcher_id,"query":request.query,"retrieval_method":rows[0].get("retrieval_method","no_matches") if rows else "no_matches","memories":[_public_workspace(x,request.researcher_id) for x in rows]}
 except Exception as exc:raise HTTPException(500,"Unable to search research memories.") from exc

@app.post("/api/research/stream")
async def research_stream(request:ResearchRequest,user:dict=Depends(current_user)):
 orchestrator=ResearchOrchestrator();uid=user["id"]
 scope=workspace_scope(uid,request.researcher_id) if request.researcher_id else None
 async def events():
  try:
   sid=request.session_id
   owned=await db.sessions.find_one({"_id":sid,"user_id":uid},{"_id":1}) if sid else None
   if not owned:sid=str(ObjectId())
   now=datetime.now(timezone.utc)
   updates={"updated_at":now}
   if scope:updates["researcher_id"]=scope
   await db.sessions.update_one({"_id":sid,"user_id":uid},{"$set":updates,"$push":{"messages":{"role":"user","content":request.query,"timestamp":now}},"$setOnInsert":{"_id":sid,"user_id":uid,"created_at":now,"title":request.query[:60]+("..." if len(request.query)>60 else "")}},upsert=True)
   yield f"data: {json.dumps({'type':'session','session_id':sid})}\n\n"
   async for update in orchestrator.run(request.query,researcher_id=scope):
    yield f"data: {json.dumps(update,default=str)}\n\n";await asyncio.sleep(0)
   report=orchestrator.get_final_report()
   if report:await db.sessions.update_one({"_id":sid,"user_id":uid},{"$push":{"messages":{"role":"assistant","content":report,"timestamp":datetime.now(timezone.utc)}},"$set":{"updated_at":datetime.now(timezone.utc),"research_challenges":orchestrator.get_research_challenges()}})
   yield f"data: {json.dumps({'type':'done'})}\n\n"
  except Exception:
   yield "data: "+json.dumps({"type":"error","message":"Research could not be completed. Check backend logs."})+"\n\n"
 return StreamingResponse(events(),media_type="text/event-stream",headers={"Cache-Control":"no-cache","X-Accel-Buffering":"no"})
@app.get("/api/sessions")
async def sessions(user:dict=Depends(current_user)):
 rows=await db.sessions.find({"user_id":user["id"]},{"messages":0}).sort("updated_at",-1).limit(20).to_list(20);return {"sessions":[_public_session(x) for x in rows]}
@app.get("/api/sessions/{session_id}")
async def session(session_id:str,user:dict=Depends(current_user)):
 row=await db.sessions.find_one({"_id":session_id,"user_id":user["id"]})
 if not row:raise HTTPException(404,"Session not found")
 return _public_session(row)
@app.delete("/api/sessions/{session_id}")
async def delete_session(session_id:str,user:dict=Depends(current_user)):
 result=await db.sessions.delete_one({"_id":session_id,"user_id":user["id"]})
 if not result.deleted_count:raise HTTPException(404,"Session not found")
 return {"message":"Session deleted"}
@app.post("/api/export/pdf/{session_id}")
async def export_pdf(session_id:str,user:dict=Depends(current_user)):
 from utils.pdf_generator import generate_pdf
 row=await db.sessions.find_one({"_id":session_id,"user_id":user["id"]})
 if not row:raise HTTPException(404,"Session not found")
 reports=[m for m in row.get("messages",[]) if m["role"]=="assistant"]
 if not reports:raise HTTPException(400,"No report to export")
 data=generate_pdf(title=row.get("title","Research Report"),content=reports[-1]["content"])
 return StreamingResponse(iter([data]),media_type="application/pdf",headers={"Content-Disposition":f"attachment; filename=research-report-{session_id[:8]}.pdf"})
if __name__=="__main__":
 import uvicorn
 uvicorn.run(app,host="0.0.0.0",port=8000,reload=True)
