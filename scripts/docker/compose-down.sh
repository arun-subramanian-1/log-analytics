#!/usr/bin/env bash
set -euo pipefail
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "${SCRIPT_DIR}/lib.sh"
check_remote
cd "${REPO_ROOT}"
docker_cmd compose -f docker-compose.yml -f docker-compose.apps.yml down
log "Stack stopped on $(docker_target_label)"
