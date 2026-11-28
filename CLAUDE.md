# telegram-issue-bot

Bot de Telegram (@AssistenteIssuesBot) para apuntar ideas, funcionalidades o arreglos
por voz o texto. faster-whisper transcribe en local, Claude Code en modo headless
refina la idea sobre un clon del repo destino y propone un borrador de issue; el bot
la crea en GitHub solo cuando el usuario pulsa "Crear". Repo destino por defecto:
`hugovelez16/saas-ski-portal` (issues en Backlog del Project). Detalle de uso y
despliegue en `README.md`.

## Repo

GitHub personal, cuenta `hugovelez16` (ahí sirven `gh` y GitHub Actions). Repo
privado `hugovelez16/telegram-issue-bot`, remoto `origin`. Rama principal `main`.

## Stack

- Python 3.12+ con uv. aiogram 3 (polling), faster-whisper (CPU, int8), SQLite.
- Claude CLI (`claude -p --output-format json --json-schema ... --resume`) y `gh`.
- Docker: imagen `node:22-bookworm-slim` con uv, gh y Claude CLI. `compose.yml`
  con volumen `bot-data` en `/data` (clon del repo, modelo whisper, SQLite, HOME).

## Estructura

- `src/issue_bot/main.py`: handlers de Telegram, filtro de usuarios autorizados,
  bloqueo por chat, botones Crear/Descartar.
- `src/issue_bot/claude_runner.py`: comando de Claude, `ALLOWED_TOOLS` y
  `DISALLOWED_TOOLS`, parseo de la salida JSON.
- `src/issue_bot/system_prompt.md`: instrucciones para Claude (se añade con
  `--append-system-prompt`).
- `src/issue_bot/replies.py`: esquema JSON de respuesta (`question` o `draft`) y
  formato para Telegram.
- `src/issue_bot/github.py`: `gh issue create/comment`, script de estado del
  Project y `git pull` del clon.
- `src/issue_bot/store.py`: sesión de Claude y borrador pendiente por chat.
- `src/issue_bot/transcribe.py`: faster-whisper.
- `src/issue_bot/whoami.py`: imprime el id de Telegram de quien escribe al bot.
- `docker/entrypoint.sh`: valida variables, clona el repo destino y arranca.
- `deploy/compose.prod.yml`: stack de producción en Komodo (imagen de GHCR).
- `.github/workflows/ci.yml`: ruff, pytest y build de la imagen en los PR a `main`.
- `.github/workflows/deploy.yml`: push a `main`: CI, imagen en GHCR (`vX.Y.Z` de
  `pyproject.toml` y `latest`), tag git y webhook a Komodo. Runners `ubuntu-latest`.

## Comandos

- Tests: `uv run pytest`. Linter: `uv run ruff check .`.
- Arrancar: `docker compose up -d --build`. Logs: `docker compose logs -f bot`.
  Parar: `docker compose down`.
- Ver el id de Telegram: `docker compose run --rm --entrypoint python bot -m issue_bot.whoami`.
- En esta máquina `docker compose` es podman-compose: no admite `build -q`.
  Todo montaje de volumen lleva sufijo `:z` (SELinux y Podman rootless).

## Reglas

1. Seguridad del diseño: Claude nunca escribe ficheros ni en GitHub. Las escrituras
   (`gh issue create/comment`) las hace `github.py` tras la confirmación del usuario.
   Cualquier herramienta nueva en `ALLOWED_TOOLS` debe ser de solo lectura, y las de
   escritura van en `DISALLOWED_TOOLS` (prevalecen sobre el `settings.json` del repo
   destino). `tests/test_core.py` lo comprueba.
2. El bot solo atiende a `TELEGRAM_ALLOWED_USER_IDS`; no relajar ese filtro.
3. Secretos: `.env` contiene `TELEGRAM_BOT_TOKEN`, `GH_TOKEN` y
   `CLAUDE_CODE_OAUTH_TOKEN`. Nunca leerlo, imprimirlo ni copiarlo a la conversación,
   a logs ni a ficheros versionados. Para usar el token, pasar por `docker compose`
   (`env_file`). Para comprobar una variable: `grep -c '^CLAVE=' .env`.
4. Dependencias: `av` está fijado a `<16` porque faster-whisper 1.2.x usa
   `av.open(metadata_errors=...)`, que PyAV 19 eliminó. No subirlo sin probar una
   transcripción real.
5. Textos al usuario en español, sin emojis; prefijos `[INFO]`, `[WARNING]`,
   `[ERROR]`, `OK`. Código e identificadores en inglés.
6. Commits en español, Conventional Commits, sin coautoría ni menciones a Claude.
   Commit y push solo cuando el usuario lo pida.
