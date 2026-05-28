#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")/.."

if [ ! -d .venv ]; then
  python3 -m venv .venv
fi

. .venv/bin/activate
export PYTHONPATH="$(cd .. && pwd)${PYTHONPATH:+:$PYTHONPATH}"

if [ -f .env ]; then
  set -a
  . ./.env
  set +a
fi

exec python -m app.server --host 127.0.0.1 --port "${PORT:-8000}"
