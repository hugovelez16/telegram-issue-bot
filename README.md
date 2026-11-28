# telegram-issue-bot

Bot de Telegram para apuntar ideas, funcionalidades o arreglos por voz o texto.
Claude Code las refina consultando el repo, hace preguntas si falta información
y propone un borrador de issue. El bot solo la crea cuando pulsas "Crear", y la
deja en el estado configurado del Project (Backlog por defecto).

## Flujo

1. Mandas una nota de voz o un texto.
2. faster-whisper transcribe el audio en local; el bot te devuelve la transcripción.
3. `claude -p` se ejecuta sobre un clon del repo, con herramientas de solo
   lectura (`Read`, `Grep`, `Glob`, `gh issue list/view`, `gh label list`,
   `git log`). Sigue `CLAUDE.md` y `.claude/skills/issue-create/SKILL.md` si existen.
4. Claude responde con preguntas o con un borrador (salida estructurada con
   `--json-schema`). La conversación continúa con `--resume`.
5. Pulsas "Crear": el bot ejecuta `gh issue create` y el script de estado del
   Project (`scripts/project-estado.sh`). Si Claude detecta una issue duplicada
   abierta, el borrador es un comentario para esa issue.

Comandos: `/nueva` o `/cancelar` descartan la conversación; `/ayuda`.

## Seguridad

- Solo responde a los ids de `TELEGRAM_ALLOWED_USER_IDS`; el resto se ignora.
- Claude no puede escribir ficheros ni en GitHub: `Edit`, `Write`, `gh issue
  create/edit/comment`, `gh pr`, `gh api`, `git push` y `curl` van en
  `--disallowedTools`, que prevalece sobre el `settings.json` del repo.
- Las escrituras en GitHub las hace el bot tras tu confirmación.
- El clon no tiene `.env` ni claves: solo lo versionado.
- `GH_TOKEN`: los Projects v2 de una cuenta de usuario no aceptan tokens
  fine-grained, así que hace falta un token classic con scopes `repo` y
  `project`. Ese token puede hacer push al repo: guárdalo solo en el `.env` del
  servidor y revócalo si el servidor se compromete. Si no necesitas el Project,
  vale un fine-grained con "Issues: read and write" y "Metadata: read" sobre el
  repo, y `STATUS_SCRIPT=` vacío.

## Despliegue

```bash
cp .env.example .env   # rellenar
docker compose up -d --build
docker compose logs -f
```

El primer arranque clona el repo y descarga el modelo de whisper en el volumen
`bot-data`. Con `small` en CPU el contenedor usa en torno a 1 GB de RAM.

Token de Claude: en una máquina con navegador, `claude setup-token`, y copia el
resultado a `CLAUDE_CODE_OAUTH_TOKEN`.

## Desarrollo

```bash
uv sync
uv run pytest
uv run ruff check .
```
