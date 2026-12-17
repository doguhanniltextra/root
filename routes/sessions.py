from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

import db

router = APIRouter(prefix="/api/sessions", tags=["sessions"])


class SessionCreateRequest(BaseModel):
    type: str
    title: str = "Yeni Sohbet"


class SessionRenameRequest(BaseModel):
    title: str


class MessageCreateRequest(BaseModel):
    role: str
    content: str
    source_items: list[dict] | None = None
    sources: list[str] | None = None
    query: str | None = None


@router.get("")
async def list_sessions():
    return db.list_sessions()


@router.post("")
async def create_session(req: SessionCreateRequest):
    if req.type not in ("rag", "chat"):
        raise HTTPException(status_code=400, detail="type 'rag' veya 'chat' olmalı.")
    return db.create_session(req.type, req.title)


@router.patch("/{session_id}")
async def rename_session(session_id: str, req: SessionRenameRequest):
    if not db.rename_session(session_id, req.title):
        raise HTTPException(status_code=404, detail="Sohbet bulunamadı.")
    return {"ok": True}


@router.delete("/{session_id}")
async def delete_session(session_id: str):
    if not db.delete_session(session_id):
        raise HTTPException(status_code=404, detail="Sohbet bulunamadı.")
    return {"ok": True}


@router.get("/{session_id}/messages")
async def get_messages(session_id: str):
    return {"messages": db.get_session_messages(session_id)}


@router.post("/{session_id}/messages")
async def add_message(session_id: str, req: MessageCreateRequest):
    if req.role not in ("user", "assistant"):
        raise HTTPException(status_code=400, detail="Geçersiz rol.")
    return db.add_message(
        session_id=session_id,
        role=req.role,
        content=req.content,
        source_items=req.source_items,
        sources=req.sources,
        query=req.query,
    )


@router.delete("/{session_id}/messages")
async def clear_messages(session_id: str):
    db.clear_session_messages(session_id)
    return {"ok": True}
