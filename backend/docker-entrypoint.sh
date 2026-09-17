#!/bin/sh
# Run Alembic migrations before starting the API when AUTO_MIGRATE=true.
# Otherwise fall back to create_all via the app's normal startup (dev).
set -e

if [ "$AUTO_MIGRATE" = "true" ]; then
    echo "Running Alembic migrations (AUTO_MIGRATE=true)..."
    alembic upgrade head
fi

exec "$@"