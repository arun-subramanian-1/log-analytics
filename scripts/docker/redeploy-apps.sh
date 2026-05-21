#!/usr/bin/env bash
# Rebuild and restart all application services (keeps infra running). Runs migrations first.
set -euo pipefail
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck source=lib.sh
source "${SCRIPT_DIR}/lib.sh"
cd "${REPO_ROOT}"

COMPOSE=(docker_cmd compose -f docker-compose.yml -f docker-compose.apps.yml)

log "Rebuilding case-management (so migrations + API match your tree)..."
"${COMPOSE[@]}" build case-management

"${SCRIPT_DIR}/migrate.sh"

log "Rebuilding and restarting all application services..."
"${COMPOSE[@]}" up -d --build
"${COMPOSE[@]}" ps
log "Done. BFF: http://localhost:8000/docs (or your remote host). Web UI: cd apps/web && npm run dev"
