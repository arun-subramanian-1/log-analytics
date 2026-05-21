# Runbook: Bedrock throttling

## Symptoms
- Diagnostic requests fail; cases remain `needs_collection` without manifest
- CloudWatch `ThrottlingException` on Bedrock

## Steps
1. Confirm `BEDROCK_ENABLED=true` and IAM policy allows `bedrock:InvokeModel`
2. Enable template fallback (automatic when invoke fails)
3. Request quota increase in AWS Console
4. Retry diagnostic via BFF: `POST /api/v1/diagnose/{case_id}`
