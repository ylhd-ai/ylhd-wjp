#!/bin/bash
set -e

export PYTHONPATH=/app

echo "Waiting for MySQL..."
until python -c "import aiomysql; print('mysql driver ok')" 2>/dev/null; do
  sleep 2
done

echo "Running Alembic migrations..."
alembic upgrade head

echo "Starting uvicorn..."
exec uvicorn app.main:app --host 0.0.0.0 --port 8001
