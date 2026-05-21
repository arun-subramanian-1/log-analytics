# Storage & Retention

[← Index](./00-index.md)

Where ingested logs and metadata live, how long they are kept, and how correlation/resolution reads them.

---

## Storage topology

```mermaid
flowchart LR
  Ingest[Ingestion] --> S3raw[(S3 portal-raw-logs)]
  Ingest --> S3art[(S3 portal-artifacts)]
  Ingest --> S3err[(S3 error-reports)]
  Ingest --> Kafka[(MSK 7d retention)]

  Kafka --> Parser[Parser workers]
  Parser --> OS[(OpenSearch events-tenant-YYYYMM)]

  Correlation --> OS
  Correlation --> PG[(Aurora PostgreSQL)]

  Resolution --> Redis[(ElastiCache Redis)]
  Resolution --> PG

  S3raw --> Glacier[(S3 Glacier tier)]
  OS --> Snap[(OpenSearch snapshot to S3)]
```

---

## Store reference

| Store | What is stored | Key / path pattern | Retention | Primary readers |
|-------|----------------|-------------------|-----------|-----------------|
| **S3 `portal-raw-logs`** | Immutable original log batches | `{tenant_id}/raw/{product}/{version}/{case_id}/{batch_id}` | 90d Standard → 1y Glacier | Parser (re-parse), audit, compliance |
| **S3 `portal-artifacts`** | Collection responses, Lane B attachments | `{tenant_id}/artifacts/{case_id}/{request_id}` | 90d | Diagnostic UI, ITSM attach |
| **S3 `error-reports`** | Lane B JSON envelopes (optional mirror) | `{tenant_id}/errors/{report_id}.json` | 90d | Audit, replay |
| **S3 `portal-source-maps`** | PDB/dSYM, JS source maps | `{product}/{build_hash}/…` | 1y | Symbolication worker |
| **MSK / Kafka** | `log.batch.*`, `log.correlated`, `resolution.*`, `itsm.*` | topic + partition key `tenant:device` | 7d (configurable) | Workers, replay |
| **OpenSearch** | `NormalizedEvent` documents, optional embeddings | index `events-{tenant}-{yyyyMM}` | 30d hot → snapshot | Correlation timeline, kNN Tier2 |
| **Aurora PostgreSQL** | cases, devices, issues, occurrences, external_tickets, audit_logs | tenant RLS | indefinite; audit ≥ 7y | Case Mgmt, Connector Hub |
| **Redis** | idempotency keys, hot playbooks, rate limits | `idempotency:{key}`, `playbook:{…}` | minutes–hours | Ingestion, Resolution |

---

## Ingest write path (Lane A)

```mermaid
sequenceDiagram
  participant Client
  participant Ingest as Ingestion
  participant S3
  participant Redis
  participant Kafka

  Client->>Ingest: multipart batch + ClientContext
  Ingest->>Redis: SET NX idempotency:batch_id
  Ingest->>S3: PUT raw bytes SSE-KMS
  Note over S3: s3://portal-raw-logs/tenant/raw/.../batch_id
  Ingest->>Kafka: LogBatchReceived
  Ingest-->>Client: batch_id, s3_uri, checksum
```

**Immutability:** raw objects are **write-once**; reprocessing uses same S3 URI. Object Lock (WORM) optional for regulated tenants.

---

## Ingest write path (Lane B)

```mermaid
sequenceDiagram
  participant SDK
  participant Ingest as Ingestion
  participant S3
  participant PG

  SDK->>Ingest: POST /errors + ClientContext + error_id
  Ingest->>PG: Insert error_report row
  SDK->>Ingest: POST attachments
  Ingest->>S3: PUT supporting logs
  Ingest->>Kafka: client.error.received
```

---

## OpenSearch document shape

Indexed after parse (Lane A) or attachment parse (Lane B):

```json
{
  "event_id": "…",
  "case_id": "…",
  "tenant_id": "…",
  "timestamp": "…",
  "level": "ERROR",
  "message": "…",
  "error_code": "AUTH_TIMEOUT",
  "module": "AuthService",
  "client_context": { "product": "…", "version": "1.5.0", "sku": "enterprise" },
  "raw_pointer": "s3://portal-raw-logs/…/batch_id",
  "signature_hash": "abc123…",
  "error_id": null
}
```

Lane B reports set `error_id` on the report row; parsed attachment events may also carry `error_id` for timeline join.

---

## Lookup paths for correlation

| Question | Store | Query |
|----------|-------|-------|
| Full timeline for case | OpenSearch | `case_id` + time range |
| Original raw file | S3 | `raw_pointer` on event |
| All batches for case | PostgreSQL | `log_batches.case_id` |
| Client metadata | PostgreSQL | `error_reports.client_context` JSONB |
| Similar historical errors | OpenSearch | kNN on `message_embedding` + filters on `sku`, `version` |
| Known issue for signature | PostgreSQL / KB | `signature_issue_map` |
| Known issue for error_id | PostgreSQL / KB | `error_id_issue_map` |

---

## Security & isolation

- **Tenant prefix** on all S3 keys and OpenSearch indices.
- **SSE-KMS** per-tenant CMK (optional).
- **RLS** on PostgreSQL (`app.current_tenant`).
- **No PII in Kafka keys** — use `tenant_id:device_id` only.

---

## Retention overrides

Per-tenant config (stored in `tenant_settings`):

| Setting | Default |
|---------|---------|
| `raw_log_retention_days` | 90 |
| `opensearch_hot_days` | 30 |
| `audit_retention_years` | 7 |
| `kafka_retention_hours` | 168 |

---

## Local development

| Service | Local substitute |
|---------|------------------|
| S3 | LocalStack `:4566`, buckets from `scripts/localstack-init.sh` |
| Kafka | `docker-compose` Confluent |
| OpenSearch | `docker-compose` single-node `:9200` |
| PostgreSQL | `docker-compose` `:5432` |

---

## Next

- [05-correlation.md](./05-correlation.md) — how OpenSearch and signatures are used
- [04-parsing.md](./04-parsing.md) — what gets written to OpenSearch
