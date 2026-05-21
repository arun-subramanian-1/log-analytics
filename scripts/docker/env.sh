# Docker remote env — safe to source from zsh (plain exports, no set -e/-u, no functions).
# Usage from repo:
#   source scripts/docker/env.sh

_ENV_DIR="${0:A:h}"
if [[ -z "${_ENV_DIR}" || "${_ENV_DIR}" == "${0}" ]]; then
  if [[ -n "${BASH_SOURCE[0]:-}" ]]; then
    _ENV_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
  else
    _ENV_DIR="$(pwd)"
  fi
fi

if [[ -f "${_ENV_DIR}/remote.env" ]]; then
  # shellcheck source=/dev/null
  source "${_ENV_DIR}/remote.env"
fi

export DOCKER_CONTEXT="${DOCKER_CONTEXT:-mac-studio-remote}"
export IMAGE_TAG="${IMAGE_TAG:-0.1.0}"
export IMAGE_REGISTRY="${IMAGE_REGISTRY:-portal}"
unset DOCKER_HOST 2>/dev/null || true
unset DOCKER_TLS_VERIFY 2>/dev/null || true

# Jira Cloud (connector-hub) — set credentials in remote.env (gitignored)
export JIRA_BASE_URL="${JIRA_BASE_URL:-}"
export JIRA_EMAIL="${JIRA_EMAIL:-}"
export JIRA_API_TOKEN="${JIRA_API_TOKEN:-}"
export JIRA_PROJECT_KEY="${JIRA_PROJECT_KEY:-EAR}"
export JIRA_ISSUE_TYPE="${JIRA_ISSUE_TYPE:-Bug}"

# Host path for bind-mounted service logs (see docker-compose.apps.yml)
_REPO_ROOT="$(cd "${_ENV_DIR}/../.." && pwd)"
export PORTAL_LOGS_DIR="${PORTAL_LOGS_DIR:-${_REPO_ROOT}/logs/docker}"

unset _ENV_DIR _REPO_ROOT
