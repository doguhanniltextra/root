import asyncio
import os

from fastapi import APIRouter, WebSocket, WebSocketDisconnect

import audio_engine
from llm_client import ask_anythingllm_sync

router = APIRouter(tags=["voice"])


@router.websocket("/ws")
async def websocket_endpoint(ws: WebSocket):
    await ws.accept()
    loop = asyncio.get_running_loop()
    try:
        while True:
            msg = await ws.receive_json()
            if msg.get("action") != "listen":
                continue

            await ws.send_json({"state": "listening"})
            wav_path = await loop.run_in_executor(None, audio_engine.record_until_silence)
            if not wav_path:
                await ws.send_json({"state": "idle"})
                continue

            await ws.send_json({"state": "processing"})
            try:
                user_text = await loop.run_in_executor(None, audio_engine.transcribe, wav_path)
            finally:
                if os.path.exists(wav_path):
                    os.remove(wav_path)

            if not user_text:
                await ws.send_json({"state": "idle"})
                continue

            await ws.send_json({"state": "processing", "user_text": user_text})

            try:
                answer, raw_sources = await loop.run_in_executor(
                    None, ask_anythingllm_sync, user_text
                )
                sources = list({
                    (s.get("title") or "bilinmeyen") if isinstance(s, dict) else str(s)
                    for s in raw_sources
                })
                audio_b64 = (
                    await loop.run_in_executor(None, audio_engine.synthesize_wav_b64, answer)
                    if answer
                    else ""
                )
            except Exception as e:
                await ws.send_json({"state": "error", "message": str(e)})
                continue

            await ws.send_json({
                "state": "speaking",
                "user_text": user_text,
                "answer": answer,
                "sources": sources,
                "audio_b64": audio_b64,
            })
    except WebSocketDisconnect:
        pass
