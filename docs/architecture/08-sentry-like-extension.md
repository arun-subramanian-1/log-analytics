# Lane B — Client-Declared error_id Extension

[← Index](./00-index.md)

Extends the portal with **Sentry-like** reporting: the client sends a stable **`error_id`** (bucket key) plus **supporting logs**. This complements **Lane A**, where the bucket is **derived automatically** from application logs.

Category B tools (PostHog, Highlight) are out of scope — they target web session analytics, not enterprise desktop log support.

---

## Dual-lane overview

```mermaid
flowchart TB
  subgraph laneA [Lane A Log streaming]
    A1[Agent or upload] --> A2[Ingestion batch API]
    A2 --> A3[Parsers]
    A3 --> A4[Signature builder]
    A4 --> A5[signature_hash]
  end

  subgraph laneB [Lane B Client error report]
    B1[App SDK] --> B2[POST /api/v1/errors]
    B2 --> B3[Trust error_id]
    B3 --> B4[Parse supporting logs]
  end

  A5 --> Catalog[Shared Issue catalog]
  B3 --> Catalog
  Catalog --> Res[Resolution + Version policy]
  Res --> ITSM[Connector Hub]
```

| | Lane A | Lane B |
|---|--------|--------|
| **Bucket ID** | `signature_hash` from logs | `error_id` from client |
| **Who defines bucket** | Server (correlation) | Client (product engineering) |
| **Logs required** | Primary input | Supporting evidence |
| **Typical client** | Agent, support portal | Instrumented desktop/service |

### Lane B trigger sources

`error_id` does **not** have to come from a `catch` block. The wire contract is the same — what differs is where the call originates:

| Trigger | Example `error_id` | When |
|---|---|---|
| Caught exception in product code | `AUTH_TIMEOUT.LOGIN.V1`, `DB_CONN.REFUSED.V1` | The app detected the failure itself |
| Periodic health check inside the app | `license.sync.stale`, `telemetry.stuck` | Background timer notices a degraded condition; no user-visible error |
| **User clicks "Report a problem"** | `user.reported.login_slow`, `user.reported.save_failed`, `user.reported.other` | App never threw, but the user is unhappy. Reusing Lane B lets the existing pipeline (case_id, throttle, reverse-payload, KB) handle it identically |
| Support analyst, via portal | `support.requested.diagnostics` | Customer rang in before any error fired; analyst queues a manifest for the device |

The `user.reported.*` namespace is reserved for the third row above. Throttling is configured with a lower cap (`services/ingestion/config/throttling.yaml`) since these are rare per-device; the server **always** returns a `reverse_payload_url` pointing at a generic diagnostics manifest (`services/ingestion/config/reverse_payloads.yaml` matches `user.reported.*` → `user-report-diagnostics-v1`) so the case timeline gets logs even though the app had nothing to attach. The KB ships catch-all and symptom playbooks (`pb-user-login-slow`, `pb-user-save-failed`, `pb-user-reported-other`) so the resolution worker never returns empty for these cases.

---

## Error report envelope

```json
{
  "client_context": { "...see 02-client-context..." },
  "error_id": "AUTH_TIMEOUT.LOGIN.V1",
  "severity": "error",
  "message": "Token validation timed out after 30s",
  "exception_type": "AuthenticationException",
  "stack_frames": [
    { "filename": "TokenValidator.java", "lineno": 142, "function": "validate" }
  ],
  "breadcrumbs": [
    { "timestamp": "...", "category": "auth", "message": "login started" }
  ],
  "idempotency_key": "client-uuid-event-001",
  "attachments": [
    { "s3_key": "presigned-or-inline-ref", "log_type": "raw_text" }
  ]
}
```

### Field rules

| Field | Required | Notes |
|-------|----------|-------|
| `client_context` | yes | product, version, event_time, tenant_id minimum |
| `error_id` | yes | Stable across releases until intentionally versioned (`…V2`) |
| `severity` | yes | `info`, `warn`, `error`, `fatal` |
| `message` | yes | Human-readable summary |
| `idempotency_key` | yes | Client-generated UUID |
| `error_instance_id` | recommended | Per-occurrence UUID from collector |
| `callsite` | recommended | Used for `source_url` in response |
| `stack_frames` | no | Used for display + optional validation |
| `breadcrumbs` | no | Timeline in case UI |
| `attachments` | no | Strongly recommended for unknown errors |

---

## Trust model

```mermaid
flowchart TB
  Ingest[Receive error report] --> Trust[error_id is primary fingerprint]
  Trust --> KBLookup[KB error_id to issue_id]
  KBLookup -->|hit| HighConf[confidence 1.0 tier=client_declared]
  KBLookup -->|miss| Candidate[Queue for KB admin]
  Attach[Parse attachments] --> Validate{Logs support error_id?}
  Validate -->|yes| HighConf
  Validate -->|no| Reduce[Reduce confidence + diagnostic]
  Validate -->|no match| FraudGuard[Flag mismatched_report]
```

**Principles:**

1. **Do not re-hash** `error_id` into a different bucket — engineering owns the taxonomy.
2. **Logs are secondary** for Lane B — used for timeline, validation, and diagnostic enrichment.
3. **Version policy still applies** — `error_id` does not bypass 1.4/1.5 regression logic.
4. **Idempotency** — duplicate `idempotency_key` returns same `report_id` (409 or 200 with same body).
5. **case_id is server-assigned** — client must not send `case_id`; throttling may return `count_only`.

---

## API endpoints

| Method | Path | Purpose |
|--------|------|---------|
| `POST` | `/api/v1/errors` | Submit error report JSON |
| `POST` | `/api/v1/errors/{report_id}/attachments` | Upload supporting log files |
| `GET` | `/api/v1/errors/{report_id}` | Poll processing status |

Auth: `X-Tenant-ID` header; `ClientContext.device_id` from install profile (POC — production adds mTLS or signed device credentials).

---

## Kafka events (planned)

| Topic | Payload |
|-------|---------|
| `client.error.received` | Full report + S3 pointers |
| `client.error.correlated` | issue_id, confidence, policy_outcome |

---

## KB mapping

```mermaid
erDiagram
  Issue ||--o{ ErrorIdMapping : lane_b
  ErrorIdMapping {
    string error_id PK
    string issue_id FK
    string product
  }
  Issue ||--o{ SignatureMapping : lane_a
```

Engineering workflow:

1. Define `error_id` in product code at throw site.
2. Register in KB admin → link to `issue_id` + playbook.
3. Optionally link equivalent `signature_hash` from Lane A for merged view.

---

## Comparison to GlitchTip / Bugsink (Category A)

| Feature | GlitchTip/Bugsink | This Lane B |
|---------|-------------------|-------------|
| Exception ingest | Sentry envelope API | Internal JSON schema |
| Fingerprint | Server stack trace | Client `error_id` |
| Desktop OS logs | No | Lane A |
| Playbooks / ITSM | Basic integrations | First-class (portal design) |
| Version regression policy | Release-based | fixed_in + deploy flag |

**Future:** optional Sentry envelope adapter that **maps** Sentry fingerprint → internal `error_id` registry for SDK compatibility without full API clone.

---

## Desktop integration (C++ POC)

| Piece | Role |
|-------|------|
| `log_collector_lib` | `REPORT_ERROR` macro → spawn `log-collector` |
| `log-collector` process | Loads install profile, builds `ClientContext`, POST `/api/v1/errors` |

Product binary does **not** bundle `ClientContext` or read profile JSON.

Other platforms: thin wrapper that spawns collector or POSTs same JSON schema.

---

## Next

- [05-correlation.md](./05-correlation.md) — merge Lane A + B
- [09-use-cases.md](./09-use-cases.md) — UC-5, UC-6
