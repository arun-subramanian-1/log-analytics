#!/usr/bin/env bash
# Architecture guard: the C++ collector must NEVER talk to S3/Kafka/Postgres
# directly. All storage egress goes through the ingestion service. This
# script fails the build if a forbidden pattern appears in clients/cpp/.
#
# Rationale: see CLAUDE.md invariant 9 and
# docs/architecture/12-client-process-model.md "Network egress invariant".

set -euo pipefail

ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
CPP_DIR="$ROOT/clients/cpp"

# Patterns that must NOT appear in client C++ source.
# Each entry: "regex|human-readable reason".
FORBIDDEN=(
  '\baws-sdk\b|AWS SDK linkage (use ingestion HTTP, not S3 client)'
  '<aws/|AWS SDK header (use ingestion HTTP, not S3 client)'
  '\bAmazonS3\b|Amazon S3 client (use ingestion HTTP)'
  '\bS3Client\b|S3 client (use ingestion HTTP)'
  '\bPutObjectRequest\b|S3 PutObject (use POST /api/v1/batches/upload or /collection/{id}/artifact)'
  '\bGetObjectRequest\b|S3 GetObject (collector must not pull from S3)'
  '\bcreatePresignedUrl\b|presigned URL (collector must not handle S3 presigns)'
  's3\.amazonaws\.com|S3 endpoint URL in client (egress must be ingestion only)'
  '\bX-Amz-|S3 signed-request header (egress must be ingestion only)'
  '\blibrdkafka\b|Kafka producer in client (collector must not publish to Kafka)'
  '\bRdKafka::|Kafka producer in client (collector must not publish to Kafka)'
  'libpq-fe\.h|Postgres client (collector must not talk to Postgres)'
)

# Choose tool: ripgrep if present (excludes binary + respects .gitignore by default).
use_rg=0
if command -v rg >/dev/null 2>&1; then
  use_rg=1
fi

violations=0

for entry in "${FORBIDDEN[@]}"; do
  pattern="${entry%%|*}"
  reason="${entry#*|}"

  if [[ $use_rg -eq 1 ]]; then
    matches=$(rg -n --no-heading \
      --glob '!build/**' \
      --glob '*.cpp' --glob '*.hpp' --glob '*.h' --glob '*.cc' --glob 'CMakeLists.txt' \
      -e "$pattern" "$CPP_DIR" 2>/dev/null || true)
  else
    matches=$(find "$CPP_DIR" \
      \( -name '*.cpp' -o -name '*.hpp' -o -name '*.h' -o -name '*.cc' -o -name 'CMakeLists.txt' \) \
      -not -path "$CPP_DIR/build/*" \
      -exec grep -EnH "$pattern" {} + 2>/dev/null || true)
  fi

  if [[ -n "$matches" ]]; then
    echo "FORBIDDEN PATTERN in clients/cpp/: $pattern"
    echo "  Reason: $reason"
    echo "  Matches:"
    echo "$matches" | sed 's/^/    /'
    echo ""
    violations=$((violations + 1))
  fi
done

if [[ $violations -gt 0 ]]; then
  echo ""
  echo "Guard FAILED: $violations forbidden pattern(s) found in clients/cpp/."
  echo "The C++ collector must not talk directly to S3/Kafka/Postgres."
  echo "See CLAUDE.md invariant 9 and docs/architecture/12-client-process-model.md."
  exit 1
fi

echo "OK: no direct S3/Kafka/Postgres usage in clients/cpp/"
