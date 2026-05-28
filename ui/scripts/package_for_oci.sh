#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")/.."

mkdir -p dist
COPYFILE_DISABLE=1 tar \
  --no-xattrs \
  --exclude='./.venv' \
  --exclude='./.env' \
  --exclude='./dist' \
  --exclude='./.pytest_cache' \
  --exclude='./.ruff_cache' \
  --exclude='./infra/terraform/.terraform' \
  --exclude='./._*' \
  --exclude='*/._*' \
  -czf dist/hermes-demo-ui.tar.gz .

printf 'Created %s\n' "dist/hermes-demo-ui.tar.gz"
