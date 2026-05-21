#!/usr/bin/env bash
# Build all portal images on the remote Docker daemon.

set -euo pipefail
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck source=lib.sh
source "${SCRIPT_DIR}/lib.sh"

check_remote
cd "${REPO_ROOT}"

# name|dockerfile path
SERVICES=(
  "bff|apps/bff/Dockerfile"
  "ingestion|services/ingestion/Dockerfile"
  "case-management|services/case-management/Dockerfile"
  "knowledge-base|services/knowledge-base/Dockerfile"
  "resolution|services/resolution/Dockerfile"
  "diagnostic|services/diagnostic/Dockerfile"
  "notification|services/notification/Dockerfile"
  "auth-adapter|services/auth-adapter/Dockerfile"
  "parser|services/parser/Dockerfile"
  "correlation|services/correlation/Dockerfile"
  "connector-hub|services/connector-hub/Dockerfile"
)

build_one() {
  local name="$1"
  local dockerfile="$2"
  local image="${IMAGE_REGISTRY}/${name}:${IMAGE_TAG}"
  log "Building ${image} (${dockerfile})"
  docker_cmd build -f "${dockerfile}" -t "${image}" .
  if [[ -n "${PUSH_REGISTRY:-}" ]]; then
    local remote_image="${PUSH_REGISTRY}/${name}:${IMAGE_TAG}"
    docker_cmd tag "${image}" "${remote_image}"
    log "Pushing ${remote_image}"
    docker_cmd push "${remote_image}"
  fi
}

for entry in "${SERVICES[@]}"; do
  name="${entry%%|*}"
  dockerfile="${entry##*|}"
  build_one "${name}" "${dockerfile}"
done

log "All images built on $(docker_target_label)"
docker_cmd images --format 'table {{.Repository}}\t{{.Tag}}\t{{.Size}}' | grep "${IMAGE_REGISTRY}" || true
