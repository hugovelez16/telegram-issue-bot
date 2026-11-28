"""Ayuda de configuración: espera mensajes al bot e imprime el id de quien escribe.

Uso: docker compose run --rm --entrypoint python bot -m issue_bot.whoami
Solo necesita TELEGRAM_BOT_TOKEN. No imprime el token.
"""

from __future__ import annotations

import json
import os
import sys
import urllib.error
import urllib.request

WAIT_ROUNDS = 5
POLL_SECONDS = 60


def get_updates(token: str, offset: int | None) -> list[dict]:
    url = f"https://api.telegram.org/bot{token}/getUpdates?timeout={POLL_SECONDS}"
    if offset is not None:
        url += f"&offset={offset}"
    try:
        with urllib.request.urlopen(url, timeout=POLL_SECONDS + 10) as resp:
            data = json.load(resp)
    except urllib.error.HTTPError as exc:
        data = json.load(exc)
    if not data.get("ok"):
        raise RuntimeError(f"[ERROR] API de Telegram: {data.get('description')}")
    return data["result"]


def main() -> int:
    token = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
    if not token:
        print("[ERROR] Falta TELEGRAM_BOT_TOKEN", file=sys.stderr)
        return 1
    print("[INFO] Esperando mensajes al bot...", flush=True)
    for round_ in range(1, WAIT_ROUNDS + 1):
        updates = get_updates(token, None)
        senders = set()
        for update in updates:
            msg = update.get("message") or update.get("edited_message") or {}
            sender = msg.get("from") or {}
            if sender:
                senders.add(
                    (sender["id"], sender.get("username") or "-", sender.get("first_name") or "")
                )
        if senders:
            for user_id, username, name in sorted(senders):
                print(f"id={user_id} usuario=@{username} nombre={name}")
            return 0
        print(f"[INFO] Sin mensajes aún ({round_}/{WAIT_ROUNDS})", flush=True)
    return 1


if __name__ == "__main__":
    sys.exit(main())
