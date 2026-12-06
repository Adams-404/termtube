"""Local SQLite storage for search history and recently played videos."""

from __future__ import annotations

import os
import sqlite3
import time
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class HistoryItem:
    video_id: str
    title: str
    channel: str
    duration_text: str
    url: str
    played_at: float


def get_history_db_path() -> Path:
    base = Path(os.environ.get("XDG_DATA_HOME") or (Path.home() / ".local" / "share"))
    return base / "termtube" / "history.db"


class HistoryManager:
    """Local-only search and playback history store."""

    def __init__(self, db_path: Path | None = None) -> None:
        self.db_path = db_path or get_history_db_path()
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_db()

    def _connect(self) -> sqlite3.Connection:
        return sqlite3.connect(self.db_path)

    def _init_db(self) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS search_history (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    query TEXT NOT NULL,
                    searched_at REAL NOT NULL
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS playback_history (
                    video_id TEXT PRIMARY KEY,
                    title TEXT NOT NULL,
                    channel TEXT NOT NULL,
                    duration_text TEXT NOT NULL,
                    url TEXT NOT NULL,
                    played_at REAL NOT NULL
                )
                """
            )

    def add_search(self, query: str) -> None:
        q = query.strip()
        if not q:
            return
        with self._connect() as conn:
            conn.execute(
                "INSERT INTO search_history (query, searched_at) VALUES (?, ?)",
                (q, time.time()),
            )

    def recent_searches(self, limit: int = 10) -> list[str]:
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT query FROM search_history
                GROUP BY query
                ORDER BY MAX(searched_at) DESC
                LIMIT ?
                """,
                (limit,),
            ).fetchall()
        return [r[0] for r in rows]

    def add_played(
        self,
        video_id: str,
        title: str,
        channel: str,
        duration_text: str,
        url: str,
    ) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO playback_history (video_id, title, channel, duration_text, url, played_at)
                VALUES (?, ?, ?, ?, ?, ?)
                ON CONFLICT(video_id) DO UPDATE SET
                    title=excluded.title,
                    channel=excluded.channel,
                    duration_text=excluded.duration_text,
                    url=excluded.url,
                    played_at=excluded.played_at
                """,
                (video_id, title, channel, duration_text, url, time.time()),
            )

    def recent_played(self, limit: int = 20) -> list[HistoryItem]:
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT video_id, title, channel, duration_text, url, played_at
                FROM playback_history
                ORDER BY played_at DESC
                LIMIT ?
                """,
                (limit,),
            ).fetchall()
        return [HistoryItem(*r) for r in rows]
