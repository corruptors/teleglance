#!/usr/bin/env bash
# TeleGlance phase-2b local backend: pipeline -> GET /digest on :8791.
# Optional env: TELEGLANCE_BOT_TOKEN (live Bot API poll),
#               TELEGLANCE_GIST=0 (skip the LLM gist step).
set -euo pipefail
cd "$(dirname "$0")/.."
exec python3 backend/server.py
