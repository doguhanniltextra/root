from fastapi import APIRouter
from fastapi.responses import PlainTextResponse, StreamingResponse
from pydantic import BaseModel

from config import DB_PATH, SYSTEM_PROMPT
from llm_client import stream_direct_chat, stream_rag_chat
from prompt_cache import DirectPromptCache

router = APIRouter(tags=["chat"])
prompt_cache = DirectPromptCache(db_path=DB_PATH, scope=SYSTEM_PROMPT)


class RagChatRequest(BaseModel):
    query: str


class ChatMessage(BaseModel):
    role: str
    content: str


class ChatRequest(BaseModel):
    messages: list[ChatMessage]


class CacheSaveRequest(BaseModel):
    prompt: str
    response: str


class CachePromptRequest(BaseModel):
    prompt: str


@router.post("/rag-chat")
async def rag_chat_endpoint(req: RagChatRequest):
    return StreamingResponse(
        stream_rag_chat(req.query),
        media_type="application/x-ndjson; charset=utf-8",
    )


@router.post("/chat")
def chat_endpoint(req: ChatRequest):
    headers = {}
    prompt = req.messages[-1].content.strip()

    cached = prompt_cache.get(prompt)
    if cached is not None:
        return PlainTextResponse(cached, headers={"X-Cache": "hit"})

    # Kaydetme butonu yine sadece ilk mesajda çıkar
    if len(req.messages) == 1 and not prompt_cache.is_blocked(prompt):
        headers["X-Cache"] = "miss"

    return StreamingResponse(
        stream_direct_chat([m.model_dump() for m in req.messages]),
        media_type="text/plain; charset=utf-8",
        headers=headers,
    )

@router.post("/cache/save")
def cache_save(req: CacheSaveRequest):
    return {"saved": prompt_cache.save(req.prompt, req.response)}


@router.post("/cache/remove")
def cache_remove(req: CachePromptRequest):
    return {"removed": prompt_cache.remove(req.prompt)}


@router.post("/cache/block")
def cache_block(req: CachePromptRequest):
    return {"blocked": prompt_cache.block(req.prompt)}