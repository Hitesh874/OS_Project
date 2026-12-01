#!/usr/bin/env bash
# entrypoint for the FastAPI backend container
# Runs database migrations (if any) then starts uvicorn
set -e

# Apply Alembic migrations if the alembic directory exists
if [ -d "backend/alembic" ]; then
  echo "Running Alembic migrations..."
  alembic upgrade head
fi

# Start the FastAPI server
exec uvicorn backend.app.main:app --host 0.0.0.0 --port 8000

