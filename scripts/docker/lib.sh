#!/usr/bin/env bash
# Shared helpers for remote Docker. Used by compose-up.sh / build-all.sh (bash subshell).
#
# Interactive zsh: do NOT source this file — use env.sh instead:
#   source scripts/docker/env.sh
#
# Or one-shot bash:
#   bash -c 'source scripts/docker/lib.sh && check_remote && docker ps'

# Strict mode ONLY when bash runs this file as a script — never when sourced (zsh or bash).
if [[ -n "${BASH_VERSION:-}" && "${BASH_SOURCE[0]}" == "${0}" ]]; then
  set -euo pipefail
fi

if [[ -n "${BASH_VERSION:-}" && -n "${BASH_SOURCE[0]:-}" ]]; then
  SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
elif [[ -n "${ZSH_VERSION:-}" ]]; then
  # shellcheck disable=SC2296
  SCRIPT_DIR="$(cd "$(dirname "${(%):-%x}")" && pwd)"
else
  SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
fi
REPO_ROOT="$(cd "${SCRIPT_DIR}/../.." && pwd)"

if [[ -f "${SCRIPT_DIR}/remote.env" ]]; then
  # shellcheck source=/dev/null
  source "${SCRIPT_DIR}/remote.env"
fi

export DOCKER_CONTEXT="${DOCKER_CONTEXT:-remote-docker}"
export REMOTE_DOCKER_HOST="${REMOTE_DOCKER_HOST:-}"
export IMAGE_TAG="${IMAGE_TAG:-0.1.0}"
export IMAGE_REGISTRY="${IMAGE_REGISTRY:-portal}"

# Jira Cloud (connector-hub) — from remote.env; passed to docker compose
export JIRA_BASE_URL="${JIRA_BASE_URL:-}"
export JIRA_EMAIL="${JIRA_EMAIL:-}"
export JIRA_API_TOKEN="${JIRA_API_TOKEN:-}"
export JIRA_PROJECT_KEY="${JIRA_PROJECT_KEY:-EAR}"
export JIRA_ISSUE_TYPE="${JIRA_ISSUE_TYPE:-Bug}"

if [[ -n "${DOCKER_CONTEXT}" ]]; then
  unset DOCKER_HOST 2>/dev/null || true
  unset DOCKER_TLS_VERIFY 2>/dev/null || true
else
  export REMOTE_DOCKER_HOST="${REMOTE_DOCKER_HOST:-tcp://remote-host.local:2375}"
  export DOCKER_HOST="${REMOTE_DOCKER_HOST}"
  if [[ "${REMOTE_DOCKER_HOST}" == tcp://* ]]; then
    export DOCKER_TLS_VERIFY=0
  fi
fi

docker_cmd() {
  docker "$@"
}

docker_target_label() {
  if [[ -n "${DOCKER_CONTEXT:-}" ]]; then
    echo "context ${DOCKER_CONTEXT}"
  else
    echo "${DOCKER_HOST:-}"
  fi
}

log() {
  echo "[docker-remote] $*"
}

check_remote() {
  if [[ -n "${DOCKER_CONTEXT:-}" ]]; then
    log "Using DOCKER_CONTEXT=${DOCKER_CONTEXT}"
    if ! docker context inspect "${DOCKER_CONTEXT}" >/dev/null 2>&1; then
      echo "ERROR: Docker context '${DOCKER_CONTEXT}' not found." >&2
      echo "  Create it: docker context create ${DOCKER_CONTEXT} --docker 'host=ssh://user@host'" >&2
      echo "  Or set DOCKER_CONTEXT in scripts/docker/remote.env" >&2
      return 1
    fi
  else
    log "Using DOCKER_HOST=${DOCKER_HOST:-}"
  fi

  if ! docker_cmd info >/dev/null 2>&1; then
    echo "ERROR: Cannot reach remote Docker ($(docker_target_label))" >&2
    if [[ -n "${DOCKER_CONTEXT:-}" ]]; then
      echo "  - Verify: docker --context ${DOCKER_CONTEXT} info" >&2
      echo "  - Inspect context: docker context inspect ${DOCKER_CONTEXT}" >&2
      echo "  - SSH/docker PATH issues: scripts/docker/README.md (#ssh-troubleshooting)" >&2
    else
      echo "  - Enable TCP 2375 on remote Docker Desktop, or use SSH in remote.env" >&2
      echo "  - Set DOCKER_CONTEXT in scripts/docker/remote.env to your context name" >&2
    fi
    return 1
  fi
  log "Connected ($(docker_target_label))"
}

# Warn zsh users who source this file (OMZ + set -u do not mix; env.sh is the supported path).
if [[ -n "${ZSH_VERSION:-}" ]]; then
  log "Loaded in zsh — use scripts/docker/env.sh next time (vars only, no OMZ issues)."
fi
