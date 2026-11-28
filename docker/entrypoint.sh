#!/usr/bin/env bash
# Prepara el clon del repo y arranca el bot.
set -euo pipefail

: "${REPO_SLUG:?[ERROR] Falta REPO_SLUG}"
: "${GH_TOKEN:?[ERROR] Falta GH_TOKEN}"
: "${CLAUDE_CODE_OAUTH_TOKEN:-${ANTHROPIC_API_KEY:?[ERROR] Falta CLAUDE_CODE_OAUTH_TOKEN o ANTHROPIC_API_KEY}}"

mkdir -p "$HOME" "$HF_HOME"
gh auth setup-git

if [[ ! -d "$REPO_DIR/.git" ]]; then
  echo "[INFO] Clonando $REPO_SLUG en $REPO_DIR"
  gh repo clone "$REPO_SLUG" "$REPO_DIR" -- --depth 200
fi

exec python -m issue_bot
