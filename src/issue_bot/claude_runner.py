"""Invocación de Claude Code en modo headless sobre el clon del repo."""

from __future__ import annotations

import asyncio
import json
from dataclasses import dataclass
from importlib import resources
from typing import Any

from .config import Config
from .replies import REPLY_SCHEMA, Reply, parse_reply

# Claude solo lee el código y consulta issues. Las escrituras en GitHub las hace
# el bot tras la confirmación del usuario (github.py).
ALLOWED_TOOLS = (
    "Read",
    "Grep",
    "Glob",
    "Bash(gh issue list:*)",
    "Bash(gh issue view:*)",
    "Bash(gh label list:*)",
    "Bash(git log:*)",
)

# Las reglas deny prevalecen sobre cualquier allow del settings.json del repo.
DISALLOWED_TOOLS = (
    "Edit",
    "Write",
    "NotebookEdit",
    "WebFetch",
    "WebSearch",
    "Bash(git push:*)",
    "Bash(git commit:*)",
    "Bash(gh issue create:*)",
    "Bash(gh issue edit:*)",
    "Bash(gh issue comment:*)",
    "Bash(gh issue close:*)",
    "Bash(gh pr:*)",
    "Bash(gh api:*)",
    "Bash(gh repo:*)",
    "Bash(curl:*)",
    "Bash(wget:*)",
)


class ClaudeError(RuntimeError):
    pass


@dataclass(frozen=True)
class ClaudeResult:
    session_id: str
    reply: Reply


def system_prompt() -> str:
    return resources.files("issue_bot").joinpath("system_prompt.md").read_text("utf-8")


def build_command(cfg: Config, session_id: str | None) -> list[str]:
    cmd = [
        cfg.claude_bin,
        "-p",
        "--output-format",
        "json",
        "--json-schema",
        json.dumps(REPLY_SCHEMA),
        "--append-system-prompt",
        system_prompt(),
        "--allowedTools",
        ",".join(ALLOWED_TOOLS),
        "--disallowedTools",
        ",".join(DISALLOWED_TOOLS),
    ]
    if cfg.claude_model:
        cmd += ["--model", cfg.claude_model]
    if session_id:
        cmd += ["--resume", session_id]
    return cmd


def parse_cli_output(raw: str) -> ClaudeResult:
    try:
        data: dict[str, Any] = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise ClaudeError(f"salida de claude no es JSON: {raw[-300:]!r}") from exc
    if data.get("is_error"):
        raise ClaudeError(str(data.get("result") or data.get("subtype"))[:500])
    session_id = data.get("session_id")
    if not session_id:
        raise ClaudeError("la salida de claude no trae session_id")
    reply = parse_reply(data.get("structured_output"), str(data.get("result") or ""))
    return ClaudeResult(session_id=session_id, reply=reply)


async def ask_claude(cfg: Config, prompt: str, session_id: str | None) -> ClaudeResult:
    """Envía el prompt por stdin (evita que los flags variádicos lo absorban)."""
    proc = await asyncio.create_subprocess_exec(
        *build_command(cfg, session_id),
        cwd=cfg.repo_dir,
        stdin=asyncio.subprocess.PIPE,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
    )
    try:
        out, err = await asyncio.wait_for(
            proc.communicate(prompt.encode("utf-8")), timeout=cfg.claude_timeout
        )
    except TimeoutError as exc:
        proc.kill()
        await proc.wait()
        raise ClaudeError(f"tiempo agotado ({cfg.claude_timeout} s)") from exc

    stdout = out.decode("utf-8", errors="replace")
    if proc.returncode != 0 and not stdout.strip():
        tail = err.decode("utf-8", errors="replace")[-500:]
        raise ClaudeError(f"claude terminó con código {proc.returncode}: {tail}")
    return parse_cli_output(stdout)
