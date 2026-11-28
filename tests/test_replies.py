from issue_bot.replies import Draft, Question, format_draft, parse_reply, truncate


def test_question():
    assert parse_reply({"kind": "question", "text": " ¿Para qué rol? "}, "") == Question(
        "¿Para qué rol?"
    )


def test_draft_new_issue():
    reply = parse_reply(
        {"kind": "draft", "title": "feat(x): algo", "labels": ["tipo/feat"], "body": "cuerpo"},
        "",
    )
    assert reply == Draft(title="feat(x): algo", body="cuerpo", labels=("tipo/feat",))


def test_draft_comment_without_title():
    reply = parse_reply({"kind": "draft", "comment_on": 12, "body": "aporte"}, "")
    assert isinstance(reply, Draft)
    assert reply.comment_on == 12


def test_invalid_structured_falls_back_to_text():
    assert parse_reply(None, "texto libre") == Question("texto libre")
    assert parse_reply({"kind": "draft", "body": "sin titulo"}, "x") == Question("x")
    assert parse_reply({"kind": "draft", "title": "t", "body": ""}, "x") == Question("x")
    assert parse_reply({"kind": "otro"}, "x") == Question("x")


def test_empty_fallback_has_warning():
    reply = parse_reply(None, "  ")
    assert isinstance(reply, Question)
    assert reply.text.startswith("[WARNING]")


def test_draft_json_roundtrip():
    draft = Draft(title="t", body="b", labels=("a", "b"), comment_on=None)
    assert Draft.from_json(draft.to_json()) == draft


def test_format_draft_and_truncate():
    text = format_draft(Draft(title="t", body="b" * 5000, labels=("l",)))
    assert len(text) <= 4000
    assert text.startswith("Borrador")
    assert "Labels: l" in text
    assert truncate("corto") == "corto"
