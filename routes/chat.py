from fastapi import APIRouter
from fastapi.responses import StreamingResponse
from pydantic import BaseModel

from llm_client import stream_direct_chat, stream_rag_chat

router = APIRouter(tags=["chat"])


class RagChatRequest(BaseModel):
    query: str


class ChatMessage(BaseModel):
    role: str
    content: str


class ChatRequest(BaseModel):
    messages: list[ChatMessage]


@router.post("/rag-chat")
async def rag_chat_endpoint(req: RagChatRequest):
    return StreamingResponse(
        stream_rag_chat(req.query),
        media_type="application/x-ndjson; charset=utf-8",
    )


@router.post("/chat")
async def chat_endpoint(req: ChatRequest):
    return StreamingResponse(
        stream_direct_chat([m.model_dump() for m in req.messages]),
        media_type="text/plain; charset=utf-8",
    )
