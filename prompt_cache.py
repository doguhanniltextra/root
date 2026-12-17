import hashlib
import re
import sqlite3
import threading
import time
from pathlib import Path


def normalize_prompt(text: str) -> str:
    return re.sub(r"\s+", " ", (text or "").strip().lower())


def build_cache_key(prompt: str, scope: str = "") -> str:
    norm = normalize_prompt(prompt)
    raw = f"direct|{scope}|{norm}".encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


class DirectPromptCache:
    def __init__(self, db_path: str | Path, scope: str = "") -> None:
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.scope = scope
        self._lock = threading.Lock()
        self._init_db()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(str(self.db_path), timeout=10.0, check_same_thread=False)
        conn.execute("PRAGMA journal_mode=WAL;")
        conn.execute("PRAGMA synchronous=NORMAL;")
        return conn

    def _init_db(self) -> None:
        with self._lock, self._connect() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS direct_cache (
                    cache_key TEXT PRIMARY KEY,
                    prompt_text TEXT NOT NULL,
                    normalized_prompt TEXT NOT NULL,
                    response_text TEXT NOT NULL,
                    created_at REAL NOT NULL,
                    hit_count INTEGER NOT NULL DEFAULT 0
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS blocked_cache_prompts (
                    cache_key TEXT PRIMARY KEY,
                    prompt_text TEXT NOT NULL,
                    normalized_prompt TEXT NOT NULL,
                    blocked_at REAL NOT NULL
                )
                """
            )

    def key_for(self, prompt: str) -> str:
        return build_cache_key(prompt, scope=self.scope)

    def is_blocked(self, prompt: str) -> bool:
        key = self.key_for(prompt)
        with self._lock, self._connect() as conn:
            row = conn.execute(
                "SELECT 1 FROM blocked_cache_prompts WHERE cache_key = ?",
                (key,),
            ).fetchone()
            return row is not None

    def get(self, prompt: str) -> str | None:
        if self.is_blocked(prompt):
            return None
        key = self.key_for(prompt)
        with self._lock, self._connect() as conn:
            row = conn.execute(
                "SELECT response_text FROM direct_cache WHERE cache_key = ?",
                (key,),
            ).fetchone()
            if row is None:
                return None
            conn.execute(
                "UPDATE direct_cache SET hit_count = hit_count + 1 WHERE cache_key = ?",
                (key,),
            )
            return str(row[0])

    def save(self, prompt: str, response_text: str) -> bool:
        if not prompt or not prompt.strip():
            return False
        if not response_text or not response_text.strip():
            return False
        if self.is_blocked(prompt):
            return False

        key = self.key_for(prompt)
        norm = normalize_prompt(prompt)
        now = time.time()
        with self._lock, self._connect() as conn:
            conn.execute(
                """
                INSERT INTO direct_cache (
                    cache_key, prompt_text, normalized_prompt, response_text, created_at, hit_count
                )
                VALUES (?, ?, ?, ?, ?, 0)
                ON CONFLICT(cache_key) DO UPDATE SET
                    prompt_text = excluded.prompt_text,
                    response_text = excluded.response_text,
                    created_at = excluded.created_at
                """,
                (key, prompt.strip(), norm, response_text, now),
            )
        return True

    def remove(self, prompt: str) -> bool:
        key = self.key_for(prompt)
        with self._lock, self._connect() as conn:
            cur = conn.execute(
                "DELETE FROM direct_cache WHERE cache_key = ?",
                (key,),
            )
            return cur.rowcount > 0

    def block(self, prompt: str) -> bool:
        if not prompt or not prompt.strip():
            return False
        key = self.key_for(prompt)
        norm = normalize_prompt(prompt)
        now = time.time()
        with self._lock, self._connect() as conn:
            conn.execute("DELETE FROM direct_cache WHERE cache_key = ?", (key,))
            conn.execute(
                """
                INSERT OR IGNORE INTO blocked_cache_prompts (
                    cache_key, prompt_text, normalized_prompt, blocked_at
                )
                VALUES (?, ?, ?, ?)
                """,
                (key, prompt.strip(), norm, now),
            )
        return True

    def unblock(self, prompt: str) -> bool:
        key = self.key_for(prompt)
        with self._lock, self._connect() as conn:
            cur = conn.execute(
                "DELETE FROM blocked_cache_prompts WHERE cache_key = ?",
                (key,),
            )
            return cur.rowcount > 0
