#!/bin/sh
# Worker process with stdout/stderr appended to mounted PORTAL_LOG_DIR.
set -eu

LOG_DIR="${PORTAL_LOG_DIR:-/var/log/portal}"
mkdir -p "$LOG_DIR"
MODULE="${PORTAL_WORKER_MODULE:-app.worker}"
LOG_FILE="${LOG_DIR}/app.log"
NAME="${SERVICE_NAME:-worker}"

echo "=== $(date -Iseconds) ${NAME} starting module=${MODULE} ===" | tee -a "$LOG_FILE"
python -m "$MODULE" 2>&1 | tee -a "$LOG_FILE"
