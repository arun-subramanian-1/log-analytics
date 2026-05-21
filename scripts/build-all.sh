#!/usr/bin/env bash
# Build every module and service in the monorepo.
#
# Usage:
#   ./scripts/build-all.sh              # Python + web + C++ + Rust
#   ./scripts/build-all.sh --docker     # Also build Docker images
#   ./scripts/build-all.sh --skip-cpp   # Skip C++ desktop clients
#   ./scripts/build-all.sh --only bff,web,ingestion
#
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
BUILD="${ROOT}/scripts/build"

SKIP_CPP=false
SKIP_AGENT=false
SKIP_WEB=false
WITH_DOCKER=false
ONLY=""

while [[ $# -gt 0 ]]; do
  case "$1" in
    --docker) WITH_DOCKER=true ;;
    --skip-cpp) SKIP_CPP=true ;;
    --skip-agent) SKIP_AGENT=true ;;
    --skip-web) SKIP_WEB=true ;;
    --only) ONLY="$2"; shift ;;
    -h|--help)
      sed -n '2,8p' "$0"
      exit 0
      ;;
    *) echo "Unknown option: $1" >&2; exit 1 ;;
  esac
  shift
done

should_run() {
  local name="$1"
  if [[ -z "${ONLY}" ]]; then
    return 0
  fi
  [[ ",${ONLY}," == *",${name},"* ]]
}

run_build() {
  local script="$1"
  local label="$2"
  if should_run "${label}"; then
    echo ""
    echo "========== ${label} =========="
    "${BUILD}/${script}"
  fi
}

START=$(date +%s)

# Order: shared first, then services, apps, native clients
run_build "build-shared-python.sh" "shared-python"
run_build "build-ingestion.sh" "ingestion"
run_build "build-parser.sh" "parser"
run_build "build-correlation.sh" "correlation"
run_build "build-resolution.sh" "resolution"
run_build "build-diagnostic.sh" "diagnostic"
run_build "build-knowledge-base.sh" "knowledge-base"
run_build "build-case-management.sh" "case-management"
run_build "build-notification.sh" "notification"
run_build "build-auth-adapter.sh" "auth-adapter"
run_build "build-bff.sh" "bff"

if [[ "${SKIP_WEB}" == "false" ]]; then
  run_build "build-web.sh" "web"
fi

if [[ "${SKIP_CPP}" == "false" ]]; then
  run_build "build-cpp-clients.sh" "cpp-clients"
fi

if [[ "${SKIP_AGENT}" == "false" ]]; then
  run_build "build-agent.sh" "agent"
fi

if [[ "${WITH_DOCKER}" == "true" ]]; then
  run_build "build-docker-images.sh" "docker-images"
fi

END=$(date +%s)
echo ""
echo "[build-all] Completed in $((END - START))s"
