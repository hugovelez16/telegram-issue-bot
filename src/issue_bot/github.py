"""Escrituras en GitHub, solo tras confirmación del usuario en Telegram."""

from __future__ import annotations

import asyncio
import tempfile
from pathlib import Path

from .config import Config
from .replies import Draft


class GitHubError(RuntimeError):
    pass


async def _run(cmd: list[str], cwd: Path) -> str:
    proc = await asyncio.create_subprocess_exec(
        *cmd,
        cwd=cwd,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
    )
    out, err = await proc.communicate()
    if proc.returncode != 0:
        raise GitHubError(f"{cmd[0]} {cmd[1]}: {err.decode(errors='replace')[-400:]}")
    return out.decode(errors="replace").strip()


def create_command(cfg: Config, draft: Draft, body_file: Path) -> list[str]:
    cmd = ["gh", "issue", "create", "--repo", cfg.repo_slug, "--title", draft.title]
    cmd += ["--body-file", str(body_file)]
    for label in draft.labels:
        cmd += ["--label", label]
    return cmd


def issue_number(url: str) -> int:
    return int(url.rstrip("/").rsplit("/", 1)[-1])


async def publish(cfg: Config, draft: Draft) -> str:
    """Crea la issue (o el comentario) y devuelve un mensaje con la URL."""
    with tempfile.NamedTemporaryFile("w", suffix=".md", encoding="utf-8", delete=False) as fh:
        fh.write(draft.body + "\n")
        body_file = Path(fh.name)
    try:
        if draft.comment_on is not None:
            url = await _run(
                ["gh", "issue", "comment", str(draft.comment_on), "--repo", cfg.repo_slug,
                 "--body-file", str(body_file)],
                cfg.repo_dir,
            )
            return f"OK Comentario añadido: {url}"

        url = await _run(create_command(cfg, draft, body_file), cfg.repo_dir)
        message = f"OK Issue creada: {url}"
        script = cfg.repo_dir / cfg.status_script
        if cfg.status_script and script.is_file():
            try:
                await _run([str(script), str(issue_number(url)), cfg.project_status], cfg.repo_dir)
                message += f"\nEstado en el Project: {cfg.project_status}"
            except GitHubError as exc:
                message += f"\n[WARNING] No se pudo fijar el estado en el Project: {exc}"
        return message
    finally:
        body_file.unlink(missing_ok=True)


async def update_repo(cfg: Config) -> None:
    await _run(["git", "pull", "--ff-only", "--quiet"], cfg.repo_dir)
