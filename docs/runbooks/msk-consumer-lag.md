# Runbook: MSK consumer lag

## Symptoms
- Cases stuck in `analyzing`
- KEDA scaled objects at max replicas
- Kafka consumer group lag increasing

## Steps
1. Check KEDA ScaledObject: `kubectl get scaledobject -n portal-prod`
2. Inspect consumer logs: `kubectl logs -l app=parser-worker -n portal-prod --tail=200`
3. Verify MSK broker health in AWS Console
4. Scale max replicas temporarily if traffic spike is legitimate
5. If poison messages, move to DLQ topic and quarantine S3 batch

## Prevention
- Idempotency keys on ingestion
- Parser golden tests in CI
