#!/usr/bin/env bash
# Run Postgres migrations (Alembic). Safe to re-run. Does not start app servers.
set -euo pipefail
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck source=lib.sh
source "${SCRIPT_DIR}/lib.sh"
cd "${REPO_ROOT}"

COMPOSE=(docker_cmd compose -f docker-compose.yml -f docker-compose.apps.yml)

log "Running Alembic migrations (case-management one-off)..."
# --entrypoint bypasses portal-entrypoint.sh (old images always start uvicorn and hang).
"${COMPOSE[@]}" run --rm --no-deps --entrypoint alembic case-management upgrade head
log "Migrations complete."
