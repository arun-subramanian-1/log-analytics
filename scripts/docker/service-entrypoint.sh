#!/bin/sh
# Uvicorn with stdout/stderr appended to mounted PORTAL_LOG_DIR (survives container restart).
set -eu

LOG_DIR="${PORTAL_LOG_DIR:-/var/log/portal}"
mkdir -p "$LOG_DIR"
PORT="${PORTAL_UVICORN_PORT:?PORTAL_UVICORN_PORT required}"
APP="${PORTAL_UVICORN_APP:-app.main:app}"
LOG_FILE="${LOG_DIR}/app.log"
NAME="${SERVICE_NAME:-service}"

echo "=== $(date -Iseconds) ${NAME} starting port=${PORT} ===" | tee -a "$LOG_FILE"
# Do not use exec with a pipe — shell must stay as PID 1 while uvicorn runs.
uvicorn "$APP" --host 0.0.0.0 --port "$PORT" 2>&1 | tee -a "$LOG_FILE"
