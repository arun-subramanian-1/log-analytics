#!/usr/bin/env bash
# Run unit tests and collect coverage under coverage/<lang>/<component>/
set -euo pipefail
set -o pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"

PY="${PYTHON:-python3}"
if [[ -x "$ROOT/.venv/bin/python" ]]; then
  PY="$ROOT/.venv/bin/python"
fi

SHARED_PY="${ROOT}/packages/shared-python/src"
# shellcheck source=coverage/test-env.sh
source "${ROOT}/scripts/coverage/test-env.sh"

mkdir -p coverage/python coverage/cpp coverage/frontend

echo "==> Coverage gate: ${COVERAGE_MIN_PCT}% minimum line coverage (override with COVERAGE_MIN_PCT=…)"

echo "==> Architecture guard: no direct S3/Kafka/Postgres in C++ collector"
"${ROOT}/scripts/guards/no-direct-s3-in-cpp.sh"

PY_COMBINED_LOG="${ROOT}/coverage/python/combined-test.log"
CPP_COMBINED_LOG="${ROOT}/coverage/cpp/combined-test.log"
: >"$PY_COMBINED_LOG"
: >"$CPP_COMBINED_LOG"

run_py_cov() {
  local name="$1"
  local work_dir="$2"
  local cov_target="$3"
  local out_dir="${ROOT}/coverage/python/${name}"
  local test_dir="${ROOT}/${work_dir}/tests"

  if [[ ! -d "$test_dir" ]]; then
    echo "[skip] No tests/ in ${work_dir}"
    return 0
  fi

  mkdir -p "$out_dir"
  echo "==> Python: ${name}"
  {
    echo ""
    echo "==================== ${name} ===================="
    echo "Started: $(date -Iseconds)"
    cd "${ROOT}/${work_dir}"
    PYTHONPATH="${SHARED_PY}:.${PYTHONPATH:-}" \
      "$PY" -m pytest tests/ -q \
        --cov="${cov_target}" \
        --cov-fail-under="${COVERAGE_MIN_PCT}" \
        --cov-report=term-missing \
        --cov-report=xml:"${out_dir}/coverage.xml" \
        --cov-report=html:"${out_dir}/html" \
        --junitxml="${out_dir}/junit.xml"
    echo "Finished: $(date -Iseconds)"
  } 2>&1 | tee -a "${PY_COMBINED_LOG}" "${out_dir}/pytest.log"
}

run_cpp_cov() {
  local label="$1"
  local ctest_filter="$2"
  local out_dir="${ROOT}/coverage/cpp/${label}"
  mkdir -p "$out_dir"
  echo "==> C++: ${label}"
  {
    echo ""
    echo "==================== cpp:${label} ===================="
    echo "Started: $(date -Iseconds)"
    ctest --test-dir "$CPP_BUILD" -R "^${ctest_filter}$" --output-on-failure
    echo "Finished: $(date -Iseconds)"
  } 2>&1 | tee -a "${CPP_COMBINED_LOG}" "${out_dir}/ctest.log"
}

echo "==> Python packages + microservices"
run_py_cov "packages/shared-python" "packages/shared-python" "portal_shared"
run_py_cov "services/ingestion" "services/ingestion" "app"
run_py_cov "services/parser" "services/parser" "app"
run_py_cov "services/correlation" "services/correlation" "app"
run_py_cov "services/resolution" "services/resolution" "app"
run_py_cov "services/diagnostic" "services/diagnostic" "app"
run_py_cov "services/knowledge-base" "services/knowledge-base" "app"
run_py_cov "services/case-management" "services/case-management" "app"
run_py_cov "services/notification" "services/notification" "app"
run_py_cov "services/auth-adapter" "services/auth-adapter" "app"
run_py_cov "services/connector-hub" "services/connector-hub" "app"
run_py_cov "apps/bff" "apps/bff" "app"

echo "==> Frontend tests + coverage"
if [[ -d apps/web/node_modules ]]; then
  {
    echo ""
    echo "==================== frontend:web ===================="
    (cd apps/web && npm run test:coverage)
  } 2>&1 | tee -a "${ROOT}/coverage/frontend/combined-test.log"
else
  echo "[skip] web (run: cd apps/web && npm install)"
fi

write_cpp_status() {
  local msg="$1"
  CPP_STATUS_MSG="$msg" ROOT="$ROOT" "$PY" -c "
import json, os, pathlib
p = pathlib.Path(os.environ['ROOT']) / 'coverage/cpp/status.json'
p.parent.mkdir(parents=True, exist_ok=True)
p.write_text(json.dumps({'message': os.environ['CPP_STATUS_MSG']}), encoding='utf-8')
"
}

echo "==> C++ client library + desktop apps"
CPP_SRC="$ROOT/clients/cpp"
CPP_BUILD="$CPP_SRC/build"
if command -v cmake >/dev/null 2>&1; then
  write_cpp_status "OK"
  cmake -S "$CPP_SRC" -B "$CPP_BUILD" -DPORTAL_BUILD_TESTS=ON -DPORTAL_ENABLE_COVERAGE=ON
  cmake --build "$CPP_BUILD"
  run_cpp_cov "log-collector-lib" "LauncherTest"
  run_cpp_cov "log-collector" "ClientContextTest|LogCollectorTest|InstallProfileTest|ProfileLoaderTest|TriggerEventTest|ParentCaptureTest"
  run_cpp_cov "workspace-desktop" "WorkspaceMainTest"
  run_cpp_cov "insights-desktop" "InsightsMainTest"
  PYTHON="$PY" "${ROOT}/scripts/coverage/cpp-lcov.sh" "$CPP_BUILD"
else
  MSG="C++ tests skipped: cmake not installed. Run: brew install cmake lcov && ./scripts/test-all.sh"
  echo "[skip] $MSG" | tee -a "${CPP_COMBINED_LOG}"
  write_cpp_status "$MSG"
fi

echo "==> Building coverage dashboards"
"$PY" "${ROOT}/scripts/coverage/build-dashboard.py"

echo ""
echo "Done. Unified views:"
echo "  open ${ROOT}/coverage/index.html           # hub"
echo "  open ${ROOT}/coverage/python/index.html   # all Python logs + links"
echo "  open ${ROOT}/coverage/cpp/index.html      # all C++ client logs + links"
echo "  ./scripts/open-coverage.sh"
