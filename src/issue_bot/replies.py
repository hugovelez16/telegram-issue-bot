"""Respuestas estructuradas de Claude: pregunta de refinado o borrador de issue."""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from typing import Any

TELEGRAM_LIMIT = 4000

REPLY_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "kind": {"type": "string", "enum": ["question", "draft"]},
        "text": {
            "type": "string",
            "description": "Si kind=question: las preguntas o el comentario para el usuario.",
        },
        "title": {"type": "string", "description": "Si kind=draft: título de la issue."},
        "labels": {"type": "array", "items": {"type": "string"}},
        "body": {"type": "string", "description": "Si kind=draft: cuerpo en markdown."},
        "comment_on": {
            "type": ["integer", "null"],
            "description": "Si la idea ya existe en una issue abierta, su número; el body se "
            "añadirá como comentario en lugar de crear una issue nueva.",
        },
    },
    "required": ["kind"],
    "additionalProperties": False,
}


@dataclass(frozen=True)
class Question:
    text: str


@dataclass(frozen=True)
class Draft:
    title: str
    body: str
    labels: tuple[str, ...] = field(default_factory=tuple)
    comment_on: int | None = None

    def to_json(self) -> str:
        data = asdict(self)
        data["labels"] = list(self.labels)
        return json.dumps(data, ensure_ascii=False)

    @classmethod
    def from_json(cls, raw: str) -> Draft:
        data = json.loads(raw)
        return cls(
            title=data["title"],
            body=data["body"],
            labels=tuple(data.get("labels") or ()),
            comment_on=data.get("comment_on"),
        )


Reply = Question | Draft


def parse_reply(structured: Any, fallback_text: str) -> Reply:
    """Interpreta structured_output; si no es válido, devuelve el texto como pregunta."""
    fallback = Question(fallback_text.strip() or "[WARNING] Claude no devolvió respuesta.")
    if not isinstance(structured, dict):
        return fallback

    kind = structured.get("kind")
    if kind == "question":
        text = structured.get("text")
        return Question(text.strip()) if isinstance(text, str) and text.strip() else fallback

    if kind == "draft":
        title = structured.get("title")
        body = structured.get("body")
        labels = structured.get("labels") or []
        comment_on = structured.get("comment_on")
        if not isinstance(body, str) or not body.strip():
            return fallback
        if comment_on is not None and not isinstance(comment_on, int):
            return fallback
        if comment_on is None and (not isinstance(title, str) or not title.strip()):
            return fallback
        if not isinstance(labels, list) or not all(isinstance(x, str) for x in labels):
            return fallback
        return Draft(
            title=(title or "").strip(),
            body=body.strip(),
            labels=tuple(labels),
            comment_on=comment_on,
        )

    return fallback


def truncate(text: str, limit: int = TELEGRAM_LIMIT) -> str:
    if len(text) <= limit:
        return text
    return text[: limit - 30].rstrip() + "\n\n[... recortado ...]"


def format_draft(draft: Draft) -> str:
    if draft.comment_on is not None:
        head = f"Comentario para la issue #{draft.comment_on}"
    else:
        labels = ", ".join(draft.labels) or "(ninguna)"
        head = f"Título: {draft.title}\nLabels: {labels}"
    return truncate(f"Borrador\n\n{head}\n\n{draft.body}")
