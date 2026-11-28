import json
from pathlib import Path

import pytest

from issue_bot.claude_runner import (
    ALLOWED_TOOLS,
    DISALLOWED_TOOLS,
    ClaudeError,
    build_command,
    parse_cli_output,
)
from issue_bot.config import Config, parse_user_ids
from issue_bot.github import create_command, issue_number
from issue_bot.replies import Draft, Question
from issue_bot.store import Store


def make_config(**overrides) -> Config:
    values = dict(
        telegram_token="x",
        allowed_user_ids=frozenset({1}),
        repo_slug="owner/repo",
        repo_dir=Path("/tmp"),
        project_status="Backlog",
        status_script="scripts/project-estado.sh",
        whisper_model="small",
        whisper_language="es",
        claude_bin="claude",
        claude_model="",
        claude_timeout=10,
        db_path=Path(":memory:"),
    )
    values.update(overrides)
    return Config(**values)


def test_parse_user_ids():
    assert parse_user_ids("1, 22,333") == frozenset({1, 22, 333})
    with pytest.raises(RuntimeError):
        parse_user_ids(" , ")


def test_build_command_resume_and_model():
    cmd = build_command(make_config(claude_model="sonnet"), "abc")
    assert cmd[:2] == ["claude", "-p"]
    assert cmd[cmd.index("--resume") + 1] == "abc"
    assert cmd[cmd.index("--model") + 1] == "sonnet"
    assert "--resume" not in build_command(make_config(), None)


def test_no_write_tools_allowed():
    for tool in ("Edit", "Write"):
        assert tool not in ALLOWED_TOOLS
        assert tool in DISALLOWED_TOOLS
    assert not any("create" in t or "push" in t for t in ALLOWED_TOOLS)


def test_parse_cli_output_structured():
    raw = json.dumps(
        {
            "is_error": False,
            "session_id": "s1",
            "result": "{}",
            "structured_output": {"kind": "question", "text": "hola"},
        }
    )
    result = parse_cli_output(raw)
    assert result.session_id == "s1"
    assert result.reply == Question("hola")


def test_parse_cli_output_errors():
    with pytest.raises(ClaudeError):
        parse_cli_output("no json")
    with pytest.raises(ClaudeError):
        parse_cli_output(json.dumps({"is_error": True, "result": "fallo"}))


def test_store_session_and_draft():
    store = Store(Path(":memory:"))
    assert store.get_session(5) is None
    store.set_session(5, "s1")
    store.set_draft(5, Draft(title="t", body="b"))
    assert store.get_session(5) == "s1"
    assert store.get_draft(5) == Draft(title="t", body="b")
    store.set_draft(5, None)
    assert store.get_draft(5) is None
    assert store.get_session(5) == "s1"
    store.reset(5)
    assert store.get_session(5) is None


def test_create_command_and_issue_number():
    cmd = create_command(make_config(), Draft(title="t", body="b", labels=("a", "b")), Path("f"))
    assert cmd.count("--label") == 2
    assert cmd[cmd.index("--repo") + 1] == "owner/repo"
    assert issue_number("https://github.com/o/r/issues/171\n") == 171
