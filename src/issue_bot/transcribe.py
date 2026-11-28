"""Transcripción local de notas de voz con faster-whisper."""

from __future__ import annotations

import asyncio
from functools import lru_cache
from pathlib import Path
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from faster_whisper import WhisperModel


@lru_cache(maxsize=1)
def _model(name: str) -> WhisperModel:
    from faster_whisper import WhisperModel

    return WhisperModel(name, device="cpu", compute_type="int8")


def transcribe_sync(path: Path, model: str, language: str) -> str:
    segments, _info = _model(model).transcribe(str(path), language=language, vad_filter=True)
    return " ".join(seg.text.strip() for seg in segments).strip()


async def transcribe(path: Path, model: str, language: str) -> str:
    return await asyncio.to_thread(transcribe_sync, path, model, language)


def preload(model: str) -> None:
    """Descarga y carga el modelo al arrancar para que el primer audio no espere."""
    _model(model)
