#!/bin/bash
# LocalStack ready.d hook — runs inside the localstack container (awslocal).
for bucket in portal-raw-logs portal-artifacts portal-source-maps portal-agent-packages; do
  awslocal s3 mb "s3://${bucket}" 2>/dev/null || true
done
