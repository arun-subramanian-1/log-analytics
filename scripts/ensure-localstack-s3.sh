#!/bin/sh
# Idempotent S3 bucket bootstrap for LocalStack (dev/POC).
# Host-side manual run: AWS_ENDPOINT_URL=http://localhost:4566 ./scripts/ensure-localstack-s3.sh
# Docker compose uses inline commands in docker-compose.yml (localstack-buckets) — no bind-mount.

set -eu

ENDPOINT="${AWS_ENDPOINT_URL:-http://localstack:4566}"
export AWS_ACCESS_KEY_ID="${AWS_ACCESS_KEY_ID:-test}"
export AWS_SECRET_ACCESS_KEY="${AWS_SECRET_ACCESS_KEY:-test}"
export AWS_DEFAULT_REGION="${AWS_DEFAULT_REGION:-us-east-1}"

AWS=(aws --endpoint-url="${ENDPOINT}")

for bucket in portal-raw-logs portal-artifacts portal-source-maps portal-agent-packages; do
  if "${AWS[@]}" s3api head-bucket --bucket "${bucket}" >/dev/null 2>&1; then
    echo "ok: s3://${bucket}"
  else
    "${AWS[@]}" s3 mb "s3://${bucket}"
    echo "created: s3://${bucket}"
  fi
done
