"""Estado por chat: sesión de Claude en curso y borrador pendiente de confirmar."""

from __future__ import annotations

import sqlite3
from pathlib import Path

from .replies import Draft


class Store:
    def __init__(self, path: Path) -> None:
        if str(path) != ":memory:":
            path.parent.mkdir(parents=True, exist_ok=True)
        self._conn = sqlite3.connect(path)
        self._conn.execute(
            "CREATE TABLE IF NOT EXISTS chats ("
            " chat_id INTEGER PRIMARY KEY,"
            " session_id TEXT,"
            " draft TEXT)"
        )
        self._conn.commit()

    def _get(self, chat_id: int, column: str) -> str | None:
        row = self._conn.execute(
            f"SELECT {column} FROM chats WHERE chat_id = ?", (chat_id,)
        ).fetchone()
        return row[0] if row else None

    def _set(self, chat_id: int, column: str, value: str | None) -> None:
        self._conn.execute(
            f"INSERT INTO chats (chat_id, {column}) VALUES (?, ?) "
            f"ON CONFLICT(chat_id) DO UPDATE SET {column} = excluded.{column}",
            (chat_id, value),
        )
        self._conn.commit()

    def get_session(self, chat_id: int) -> str | None:
        return self._get(chat_id, "session_id")

    def set_session(self, chat_id: int, session_id: str) -> None:
        self._set(chat_id, "session_id", session_id)

    def get_draft(self, chat_id: int) -> Draft | None:
        raw = self._get(chat_id, "draft")
        return Draft.from_json(raw) if raw else None

    def set_draft(self, chat_id: int, draft: Draft | None) -> None:
        self._set(chat_id, "draft", draft.to_json() if draft else None)

    def reset(self, chat_id: int) -> None:
        self._conn.execute("DELETE FROM chats WHERE chat_id = ?", (chat_id,))
        self._conn.commit()
