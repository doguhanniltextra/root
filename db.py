import json
import os
import re
import sqlite3
import time
import uuid
from pathlib import Path

DATA_DIR = Path(__file__).parent / "data"
DB_PATH = DATA_DIR / "root.db"
LEGACY_JSON_PATH = DATA_DIR / "sessions.json"

MAX_SOURCE_ITEMS = 5
MAX_SOURCE_TEXT_LEN = 350


def _get_conn() -> sqlite3.Connection:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL;")
    conn.execute("PRAGMA foreign_keys=ON;")
    return conn


def clean_source_items(raw_items: list | None) -> list[dict]:
    """Metadata çöplerini temizler, skor sıralı ilk 5 kaynağı ve kısa snippet'i tutar."""
    if not raw_items or not isinstance(raw_items, list):
        return []

    cleaned = []
    for item in raw_items:
        if not isinstance(item, dict):
            continue
        text = str(item.get("text") or "")
        text = re.sub(r"^passage:\s*", "", text, flags=re.IGNORECASE)
        text = re.sub(r"<document_metadata>[\s\S]*?</document_metadata>", "", text, flags=re.IGNORECASE)
        text = re.sub(r"\s+", " ", text).strip()
        if len(text) > MAX_SOURCE_TEXT_LEN:
            text = text[:MAX_SOURCE_TEXT_LEN].rstrip() + "…"

        cleaned.append({
            "title": str(item.get("title") or "Kaynak"),
            "text": text,
            "score": item.get("score"),
        })

    cleaned.sort(
        key=lambda x: x["score"] if isinstance(x["score"], (int, float)) else -1,
        reverse=True,
    )
    return cleaned[:MAX_SOURCE_ITEMS]


def init_db() -> None:
    with _get_conn() as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS sessions (
                id TEXT PRIMARY KEY,
                type TEXT NOT NULL CHECK(type IN ('rag', 'chat')),
                title TEXT NOT NULL,
                updated_at INTEGER NOT NULL
            );

            CREATE TABLE IF NOT EXISTS messages (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                session_id TEXT NOT NULL,
                role TEXT NOT NULL CHECK(role IN ('user', 'assistant')),
                content TEXT NOT NULL,
                source_items_json TEXT,
                sources_json TEXT,
                query TEXT,
                created_at INTEGER NOT NULL,
                FOREIGN KEY (session_id) REFERENCES sessions(id) ON DELETE CASCADE
            );

            CREATE INDEX IF NOT EXISTS idx_sessions_type_updated
                ON sessions(type, updated_at DESC);

            CREATE INDEX IF NOT EXISTS idx_messages_session
                ON messages(session_id, id ASC);
            """
        )

    _migrate_legacy_json()


def _migrate_legacy_json() -> None:
    if not LEGACY_JSON_PATH.exists():
        return

    with _get_conn() as conn:
        count = conn.execute("SELECT COUNT(*) FROM sessions").fetchone()[0]
        if count > 0:
            return

        try:
            raw = json.loads(LEGACY_JSON_PATH.read_text(encoding="utf-8"))
        except Exception:
            return

        now_ms = int(time.time() * 1000)
        for stype in ("rag", "chat"):
            items = raw.get(stype) or []
            if not isinstance(items, list):
                continue
            for s in items:
                if not isinstance(s, dict):
                    continue
                sid = str(s.get("id") or uuid.uuid4().hex[:12])
                title = str(s.get("title") or "Yeni Sohbet")
                updated_at = int(s.get("updatedAt") or now_ms)
                conn.execute(
                    "INSERT OR IGNORE INTO sessions (id, type, title, updated_at) VALUES (?, ?, ?, ?)",
                    (sid, stype, title, updated_at),
                )
                for m in s.get("messages") or []:
                    if not isinstance(m, dict):
                        continue
                    role = m.get("role") if m.get("role") in ("user", "assistant") else "user"
                    content = str(m.get("content") or "")
                    source_items = clean_source_items(m.get("source_items"))
                    sources = m.get("sources") if isinstance(m.get("sources"), list) else []
                    query = str(m.get("query") or "")
                    conn.execute(
                        """
                        INSERT INTO messages
                            (session_id, role, content, source_items_json, sources_json, query, created_at)
                        VALUES (?, ?, ?, ?, ?, ?, ?)
                        """,
                        (
                            sid,
                            role,
                            content,
                            json.dumps(source_items, ensure_ascii=False) if source_items else None,
                            json.dumps(sources, ensure_ascii=False) if sources else None,
                            query or None,
                            updated_at,
                        ),
                    )


def list_sessions(session_type: str | None = None) -> dict:
    with _get_conn() as conn:
        if session_type in ("rag", "chat"):
            rows = conn.execute(
                "SELECT id, type, title, updated_at FROM sessions WHERE type = ? ORDER BY updated_at DESC",
                (session_type,),
            ).fetchall()
        else:
            rows = conn.execute(
                "SELECT id, type, title, updated_at FROM sessions ORDER BY updated_at DESC"
            ).fetchall()

    result = {"rag": [], "chat": []}
    for r in rows:
        result[r["type"]].append({
            "id": r["id"],
            "title": r["title"],
            "updatedAt": r["updated_at"],
        })
    return result


def create_session(session_type: str, title: str = "Yeni Sohbet") -> dict:
    if session_type not in ("rag", "chat"):
        raise ValueError("Geçersiz session type")
    sid = uuid.uuid4().hex[:12]
    now_ms = int(time.time() * 1000)
    with _get_conn() as conn:
        conn.execute(
            "INSERT INTO sessions (id, type, title, updated_at) VALUES (?, ?, ?, ?)",
            (sid, session_type, title.strip() or "Yeni Sohbet", now_ms),
        )
    return {"id": sid, "type": session_type, "title": title.strip() or "Yeni Sohbet", "updatedAt": now_ms}


def rename_session(session_id: str, title: str) -> bool:
    clean = title.strip()
    if not clean:
        return False
    now_ms = int(time.time() * 1000)
    with _get_conn() as conn:
        cur = conn.execute(
            "UPDATE sessions SET title = ?, updated_at = ? WHERE id = ?",
            (clean, now_ms, session_id),
        )
        return cur.rowcount > 0


def delete_session(session_id: str) -> bool:
    with _get_conn() as conn:
        cur = conn.execute("DELETE FROM sessions WHERE id = ?", (session_id,))
        return cur.rowcount > 0


def clear_session_messages(session_id: str) -> bool:
    now_ms = int(time.time() * 1000)
    with _get_conn() as conn:
        conn.execute("DELETE FROM messages WHERE session_id = ?", (session_id,))
        cur = conn.execute(
            "UPDATE sessions SET title = ?, updated_at = ? WHERE id = ?",
            ("Yeni Sohbet", now_ms, session_id),
        )
        return cur.rowcount > 0


def get_session_messages(session_id: str) -> list[dict]:
    with _get_conn() as conn:
        rows = conn.execute(
            """
            SELECT id, role, content, source_items_json, sources_json, query, created_at
            FROM messages
            WHERE session_id = ?
            ORDER BY id ASC
            """,
            (session_id,),
        ).fetchall()

    messages = []
    for r in rows:
        item = {
            "id": r["id"],
            "role": r["role"],
            "content": r["content"],
            "createdAt": r["created_at"],
        }
        if r["source_items_json"]:
            item["source_items"] = json.loads(r["source_items_json"])
        if r["sources_json"]:
            item["sources"] = json.loads(r["sources_json"])
        if r["query"]:
            item["query"] = r["query"]
        messages.append(item)
    return messages


def add_message(
    session_id: str,
    role: str,
    content: str,
    source_items: list | None = None,
    sources: list | None = None,
    query: str | None = None,
) -> dict:
    now_ms = int(time.time() * 1000)
    cleaned_items = clean_source_items(source_items)
    clean_sources = sources if isinstance(sources, list) else []

    with _get_conn() as conn:
        cur = conn.execute(
            """
            INSERT INTO messages
                (session_id, role, content, source_items_json, sources_json, query, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                session_id,
                role,
                content,
                json.dumps(cleaned_items, ensure_ascii=False) if cleaned_items else None,
                json.dumps(clean_sources, ensure_ascii=False) if clean_sources else None,
                query or None,
                now_ms,
            ),
        )
        conn.execute(
            "UPDATE sessions SET updated_at = ? WHERE id = ?",
            (now_ms, session_id),
        )
        msg_id = cur.lastrowid

    return {
        "id": msg_id,
        "role": role,
        "content": content,
        "source_items": cleaned_items,
        "sources": clean_sources,
        "query": query or "",
        "createdAt": now_ms,
    }
