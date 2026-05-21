#!/usr/bin/env bash
# Verify remote Docker context (same model as `docker context use <name>`).

set -euo pipefail
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck source=lib.sh
source "${SCRIPT_DIR}/lib.sh"

CONTEXT_NAME="${1:-${DOCKER_CONTEXT}}"

export DOCKER_CONTEXT="${CONTEXT_NAME}"
unset DOCKER_HOST
unset DOCKER_TLS_VERIFY

if docker context inspect "${CONTEXT_NAME}" >/dev/null 2>&1; then
  log "Context '${CONTEXT_NAME}' exists"
else
  if [[ -n "${REMOTE_DOCKER_HOST:-}" ]]; then
    log "Creating context '${CONTEXT_NAME}' from REMOTE_DOCKER_HOST=${REMOTE_DOCKER_HOST}"
    docker context create "${CONTEXT_NAME}" --docker "host=${REMOTE_DOCKER_HOST}"
  else
    echo "ERROR: Context '${CONTEXT_NAME}' not found and REMOTE_DOCKER_HOST is unset." >&2
    echo "  Create manually: docker context create ${CONTEXT_NAME} --docker 'host=ssh://user@host'" >&2
    echo "  Or add REMOTE_DOCKER_HOST to scripts/docker/remote.env for auto-create." >&2
    exit 1
  fi
fi

check_remote

log "Scripts use DOCKER_CONTEXT=${DOCKER_CONTEXT}"
echo "  (equivalent to: docker context use ${CONTEXT_NAME})"
echo ""
echo "Optional — make this context your CLI default:"
echo "  docker context use ${CONTEXT_NAME}"
