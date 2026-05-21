# Observability, Metrics & Repository Mapping

[← Index](./00-index.md)

---

## Key metrics

| Metric | Why it matters |
|--------|----------------|
| `signature_match_rate` | KB coverage (Lane A) |
| `error_id_match_rate` | KB coverage (Lane B) |
| `resolution_time_p95` | Customer experience |
| `regression_detection_count` | Post-fix quality |
| `suppressed_occurrences_by_version` | 1.5 noise vs 1.4 signal |
| `suppressed_occurrences_by_sku` | Edition scoping |
| `itsm_sync_lag_seconds` | Connector Hub health |
| `itsm_dlq_depth` | Failed Jira/SF calls |
| `parser_error_rate_by_log_type` | Windows vs macOS vs raw |
| `lane_b_validation_mismatch_rate` | Client error_id vs log agreement |
| `s3_ingest_bytes_by_tenant` | Storage growth |

---

## Tracing

W3C `traceparent` from BFF → ingestion → Kafka consumers → Connector Hub.  
Baggage: `tenant_id`, `case_id`, `product`, `error_id` (if Lane B).

OpenTelemetry → X-Ray (AWS) or console (local).

---

## Logging

Structured JSON (`structlog`); correlation id = `case_id` or `report_id`.

---

## Excalidraw layout guide

Redraw in **eight frames** for interviews:

1. **ClientContext** — required/recommended fields box.  
2. **Dual ingest** — Lane A vs Lane B converging.  
3. **Storage** — S3 + OpenSearch + PG (from [03-storage-and-retention.md](./03-storage-and-retention.md)).  
4. **Parse plane** — three parsers → NormalizedEvent.  
5. **Correlation** — signature + error_id + merge.  
6. **Resolution + version** — 1.4/1.5 diamond.  
7. **ITSM** — Connector Hub center, Jira + SF, webhooks back.  
8. **Sequences** — UC-5 (Lane B happy path) + UC-4 (regression).

---

## Repository mapping

| Design component | Status | Code path |
|------------------|--------|-----------|
| Raw text parser | Implemented | `services/parser/app/parsers/raw_text.py` |
| Windows parser | Implemented | `services/parser/app/parsers/windows_event.py` |
| macOS parser | Implemented | `services/parser/app/parsers/macos_unified.py` |
| Signature build | Implemented | `services/correlation/app/worker.py` |
| Rule resolution | Implemented | `services/resolution/app/worker.py` |
| Knowledge Base | Implemented | `services/knowledge-base/` |
| ClientContext + Lane B models | Implemented | `packages/shared-python/src/portal_shared/` |
| Lane B error API + throttle | Implemented | `services/ingestion/app/main.py` |
| Server case_id mapping | Implemented | `services/case-management/` + `error_case_mappings` |
| `log_collector_lib` | Implemented | `clients/cpp/log-collector-lib/` |
| Collector process | Implemented | `clients/cpp/log-collector/` |
| Reverse-payload Ed25519 | Implemented (POC) | `services/ingestion/app/reverse_payload_*.py` |
| error_id KB maps | Partial | `services/knowledge-base/` |
| Connector Hub Jira (POC) | **Implemented** | `services/connector-hub/` — label dedup, API token |
| ITSM webhooks (Jira/SF inbound) | **Planned** | `services/connector-hub/` |

---

## Related ADRs

- [001-monorepo-structure.md](../adr/001-monorepo-structure.md)
- [002-kafka-over-sqs.md](../adr/002-kafka-over-sqs.md)
- [003-rule-first-ai-second.md](../adr/003-rule-first-ai-second.md)

---

## Runbooks

- [MSK consumer lag](../runbooks/msk-consumer-lag.md)
- [Bedrock throttling](../runbooks/bedrock-throttling.md)
