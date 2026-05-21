#!/usr/bin/env bash
# Start infra + app stack on remote Docker.

set -euo pipefail
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck source=lib.sh
source "${SCRIPT_DIR}/lib.sh"

check_remote
cd "${REPO_ROOT}"

export IMAGE_REGISTRY IMAGE_TAG
export JIRA_BASE_URL JIRA_EMAIL JIRA_API_TOKEN JIRA_PROJECT_KEY JIRA_ISSUE_TYPE

LOG_ROOT="${REPO_ROOT}/logs/docker"
mkdir -p \
  "${LOG_ROOT}/bff" \
  "${LOG_ROOT}/ingestion" \
  "${LOG_ROOT}/case-management" \
  "${LOG_ROOT}/connector-hub" \
  "${LOG_ROOT}/knowledge-base" \
  "${LOG_ROOT}/resolution" \
  "${LOG_ROOT}/diagnostic" \
  "${LOG_ROOT}/notification" \
  "${LOG_ROOT}/auth-adapter" \
  "${LOG_ROOT}/parser-worker" \
  "${LOG_ROOT}/correlation-worker" \
  "${LOG_ROOT}/resolution-worker" \
  "${LOG_ROOT}/diagnostic-worker"
chmod +x "${SCRIPT_DIR}/portal-entrypoint.sh" 2>/dev/null || true
log "Service logs (host): ${LOG_ROOT}/<service>/app.log"

log "Starting infrastructure (postgres, kafka, redis, opensearch, localstack)..."
docker_cmd compose -f docker-compose.yml up -d

log "Ensuring LocalStack S3 buckets (one-off)..."
docker_cmd compose -f docker-compose.yml run --rm localstack-buckets

log "Waiting for postgres..."
sleep 8

log "Running database migrations..."
"${SCRIPT_DIR}/migrate.sh"

log "Starting application services..."
docker_cmd compose -f docker-compose.yml -f docker-compose.apps.yml up -d --build

log "Stack running on $(docker_target_label)"
docker_cmd compose -f docker-compose.yml -f docker-compose.apps.yml ps

log "Admin UIs:"
log "  Adminer (Postgres)      http://localhost:8080"
log "  OpenSearch Dashboards   http://localhost:5601   (Discover → events-* index)"
log "  S3 Browser (LocalStack) http://localhost:8334   (portal-raw-logs, portal-artifacts)"
log "  LocalStack S3 endpoint  http://localhost:4566"
