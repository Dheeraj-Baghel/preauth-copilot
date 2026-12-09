#!/bin/sh
# Start the backend on a host: bring the database up to date, make sure the starting
# records exist, keep a worker running, and serve the API.
set -e
cd /app/backend

uv run --no-sync python -m preauth_backend.cli migrate
uv run --no-sync python -m preauth_backend.cli seed --verify-policies

# The worker reads documents and runs the checks. If it stops, start it again.
(
  while true; do
    uv run --no-sync python -m preauth_backend.cli worker || true
    sleep 3
  done
) &

# The host says which port to listen on.
exec uv run --no-sync uvicorn preauth_backend.main:app --host 0.0.0.0 --port "${PORT:-10000}"
