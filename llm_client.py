import json
from typing import AsyncGenerator

import httpx
import requests

import config
import db


def ask_anythingllm_sync(question: str) -> tuple[str, list[dict]]:
    """Sesli WebSocket akışı için senkron RAG sorgusu."""
    headers = {
        "Authorization": f"Bearer {config.API_KEY}",
        "Content-Type": "application/json",
    }
    payload = {"message": question, "mode": "query"}
    resp = requests.post(config.ANYTHINGLLM_URL, headers=headers, json=payload, timeout=120)
    resp.raise_for_status()
    data = resp.json()
    return data.get("textResponse", ""), data.get("sources", [])


async def stream_rag_chat(query: str) -> AsyncGenerator[str, None]:
    headers = {
        "Authorization": f"Bearer {config.API_KEY}",
        "Content-Type": "application/json",
        "Accept": "text/event-stream",
    }
    payload = {"message": query, "mode": "chat"}

    try:
        async with httpx.AsyncClient(timeout=None) as client:
            async with client.stream(
                "POST", config.ANYTHINGLLM_STREAM_URL, headers=headers, json=payload
            ) as resp:
                resp.raise_for_status()
                async for line in resp.aiter_lines():
                    if not line or not line.startswith("data: "):
                        continue
                    data_str = line[6:].strip()
                    if not data_str or data_str == "[DONE]":
                        continue
                    try:
                        chunk = json.loads(data_str)
                    except json.JSONDecodeError:
                        continue

                    text_response = chunk.get("textResponse")
                    if text_response:
                        yield json.dumps({"type": "token", "content": text_response}) + "\n"

                    raw_sources = chunk.get("sources") or []
                    if raw_sources:
                        cleaned_items = db.clean_source_items(raw_sources)
                        sources_names = list(dict.fromkeys(s["title"] for s in cleaned_items))
                        yield json.dumps({
                            "type": "sources",
                            "source_items": cleaned_items,
                            "sources": sources_names,
                        }) + "\n"
    except Exception as e:
        yield json.dumps({"type": "error", "content": str(e)}) + "\n"


async def stream_direct_chat(messages: list[dict]) -> AsyncGenerator[str, None]:
    payload = {
        "messages": [{"role": "system", "content": config.SYSTEM_PROMPT}] + messages,
        "temperature": 0.3,
        "top_p": 0.9,
        "max_tokens": 1024,
        "stream": True,
        "stop": ["<|im_end|>", "<|endoftext|>", "\nuser\n", "\nUser\n"],
    }

    try:
        async with httpx.AsyncClient(timeout=None) as client:
            async with client.stream("POST", config.LLAMA_CHAT_URL, json=payload) as resp:
                resp.raise_for_status()
                async for line in resp.aiter_lines():
                    if not line or not line.startswith("data: "):
                        continue
                    data_str = line[6:].strip()
                    if data_str == "[DONE]":
                        break
                    try:
                        chunk = json.loads(data_str)
                        delta = chunk["choices"][0].get("delta", {}).get("content")
                        if delta:
                            yield delta
                    except (json.JSONDecodeError, KeyError, IndexError):
                        continue
    except Exception as e:
        yield f"\n\n[Hata: {e}]"

from tools.registry import TOOLS_SCHEMA, execute_tool


async def stream_direct_chat(messages: list[dict]) -> AsyncGenerator[str, None]:
    full_messages = [{"role": "system", "content": config.SYSTEM_PROMPT}] + messages

    try:
        async with httpx.AsyncClient(timeout=120) as client:
            # 1. Adım: Tool gerekiyor mu?
            probe_payload = {
                "messages": full_messages,
                "tools": TOOLS_SCHEMA,
                "tool_choice": "auto",
                "temperature": 0.2,
                "max_tokens": 512,
                "stream": False,
            }
            probe_resp = await client.post(config.LLAMA_CHAT_URL, json=probe_payload)
            probe_resp.raise_for_status()
            choice = probe_resp.json()["choices"][0]["message"]
            tool_calls = choice.get("tool_calls") or []

            if not tool_calls:
                content = choice.get("content") or ""
                if content:
                    yield content
                return

            # 2. Adım: İstenen tool'ları çalıştır
            full_messages.append(choice)
            for tc in tool_calls:
                fn = tc.get("function") or {}
                name = fn.get("name", "")
                args_str = fn.get("arguments", "{}")
                result_str = execute_tool(name, args_str)
                full_messages.append({
                    "role": "tool",
                    "tool_call_id": tc.get("id", name),
                    "name": name,
                    "content": result_str,
                })

            # 3. Adım: Tool sonuçlarıyla final Türkçe yanıtı stream et
            final_payload = {
                "messages": full_messages,
                "temperature": 0.3,
                "top_p": 0.9,
                "max_tokens": 1024,
                "stream": True,
                "stop": ["<|im_end|>", "<|endoftext|>", "\nuser\n", "\nUser\n"],
            }
            async with client.stream("POST", config.LLAMA_CHAT_URL, json=final_payload) as resp:
                resp.raise_for_status()
                async for line in resp.aiter_lines():
                    if not line or not line.startswith("data: "):
                        continue
                    data_str = line[6:].strip()
                    if data_str == "[DONE]":
                        break
                    try:
                        chunk = json.loads(data_str)
                        delta = chunk["choices"][0].get("delta", {}).get("content")
                        if delta:
                            yield delta
                    except (json.JSONDecodeError, KeyError, IndexError):
                        continue
    except Exception as e:
        yield f"\n\n[Hata: {e}]"
