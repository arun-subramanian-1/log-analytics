#!/bin/sh
# Start uvicorn (PORTAL_UVICORN_PORT) or a worker (PORTAL_WORKER_MODULE). Logs to PORTAL_LOG_DIR.
# If the container command is overridden (e.g. `alembic upgrade head`), run that instead.
set -eu

if [ "$#" -gt 0 ]; then
  exec "$@"
fi

LOG_DIR="${PORTAL_LOG_DIR:-/var/log/portal}"
mkdir -p "$LOG_DIR"
LOG_FILE="${LOG_DIR}/app.log"
NAME="${SERVICE_NAME:-service}"

if [ -n "${PORTAL_WORKER_MODULE:-}" ]; then
  echo "=== $(date -Iseconds) ${NAME} worker=${PORTAL_WORKER_MODULE} ===" | tee -a "$LOG_FILE"
  python -m "${PORTAL_WORKER_MODULE}" 2>&1 | tee -a "$LOG_FILE"
elif [ -n "${PORTAL_UVICORN_PORT:-}" ]; then
  APP="${PORTAL_UVICORN_APP:-app.main:app}"
  echo "=== $(date -Iseconds) ${NAME} uvicorn port=${PORTAL_UVICORN_PORT} ===" | tee -a "$LOG_FILE"
  uvicorn "$APP" --host 0.0.0.0 --port "${PORTAL_UVICORN_PORT}" 2>&1 | tee -a "$LOG_FILE"
else
  echo "portal-entrypoint: set PORTAL_UVICORN_PORT or PORTAL_WORKER_MODULE" >&2
  exit 1
fi
