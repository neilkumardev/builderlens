#!/bin/bash
# Run API + dashboard locally without Docker (SQLite). Ctrl-C stops both.
set -euo pipefail
cd "$(dirname "$0")/.."
mkdir -p .secrets && chmod 700 .secrets
[ -f .secrets/auth_secret ] || (umask 077; .venv/bin/python -c 'import secrets;print(secrets.token_urlsafe(48))' > .secrets/auth_secret)
.venv/bin/alembic upgrade head
.venv/bin/uvicorn server.app:app --port 8000 --reload --reload-dir server --reload-dir builderlens &
API=$!
trap 'kill $API' EXIT
cd web && AUTH_SECRET="$(cat ../.secrets/auth_secret)" npm run dev
