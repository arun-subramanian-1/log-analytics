# ADR 002: Amazon MSK (Kafka) over SQS

## Status
Accepted

## Context
Log batches must be processed in order per device; replay needed for reprocessing.

## Decision
Use Kafka (MSK) with partition key `tenant_id + device_id`.

## Consequences
- KEDA scales consumers on lag
- Higher operational complexity than SQS; justified for ordering and replay
