#!/usr/bin/env sh
set -eu

VAULT_PATH="${OBSIDIAN_VAULT_PATH:-/app/sample_vault}"
SEED_VAULT_PATH="${SEED_VAULT_PATH:-/app/sample_vault_seed}"

mkdir -p "$VAULT_PATH"
if [ -d "$SEED_VAULT_PATH" ] && [ -z "$(find "$VAULT_PATH" -mindepth 1 -maxdepth 1 2>/dev/null)" ]; then
  echo "Seeding vault volume from $SEED_VAULT_PATH"
  cp -R "$SEED_VAULT_PATH"/. "$VAULT_PATH"/
fi

if [ -n "${DATABASE_URL:-}" ]; then
  python /app/docker/wait_for_database.py "$DATABASE_URL"
fi

if [ "$#" -gt 0 ]; then
  exec "$@"
fi

exec uvicorn app.main:app --host 0.0.0.0 --port 8000
