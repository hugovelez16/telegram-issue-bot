"""Configuración del bot leída de variables de entorno."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path


def _required(name: str) -> str:
    value = os.environ.get(name, "").strip()
    if not value:
        raise RuntimeError(f"[ERROR] Falta la variable de entorno {name}")
    return value


def parse_user_ids(raw: str) -> frozenset[int]:
    """Convierte "123, 456" en {123, 456}. Exige al menos un id."""
    ids = frozenset(int(part) for part in raw.replace(" ", "").split(",") if part)
    if not ids:
        raise RuntimeError("[ERROR] TELEGRAM_ALLOWED_USER_IDS no contiene ningún id")
    return ids


@dataclass(frozen=True)
class Config:
    telegram_token: str
    allowed_user_ids: frozenset[int]
    repo_slug: str
    repo_dir: Path
    project_status: str
    status_script: str
    whisper_model: str
    whisper_language: str
    claude_bin: str
    claude_model: str
    claude_timeout: int
    db_path: Path

    @classmethod
    def from_env(cls) -> Config:
        return cls(
            telegram_token=_required("TELEGRAM_BOT_TOKEN"),
            allowed_user_ids=parse_user_ids(_required("TELEGRAM_ALLOWED_USER_IDS")),
            repo_slug=_required("REPO_SLUG"),
            repo_dir=Path(os.environ.get("REPO_DIR", "/data/repo")),
            project_status=os.environ.get("PROJECT_STATUS", "Backlog"),
            status_script=os.environ.get("STATUS_SCRIPT", "scripts/project-estado.sh"),
            whisper_model=os.environ.get("WHISPER_MODEL", "small"),
            whisper_language=os.environ.get("WHISPER_LANGUAGE", "es"),
            claude_bin=os.environ.get("CLAUDE_BIN", "claude"),
            claude_model=os.environ.get("CLAUDE_MODEL", ""),
            claude_timeout=int(os.environ.get("CLAUDE_TIMEOUT", "600")),
            db_path=Path(os.environ.get("DB_PATH", "/data/bot.sqlite3")),
        )
