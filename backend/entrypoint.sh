#!/bin/bash
set -e

export PYTHONPATH=/app

if [ "$#" -gt 0 ]; then
  exec "$@"
fi

echo "Waiting for MySQL..."
until python -c "import aiomysql; print('mysql driver ok')" 2>/dev/null; do
  sleep 2
done

echo "Running Alembic migrations..."
alembic upgrade head

echo "Starting uvicorn..."
if [ "$DEV" = "1" ]; then
  echo "  (dev mode: --reload enabled, watching /app/app)"
  exec uvicorn app.main:app --host 0.0.0.0 --port 8001 --reload --reload-dir /app/app
else
  exec uvicorn app.main:app --host 0.0.0.0 --port 8001
fi
