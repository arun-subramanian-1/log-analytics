# Portal case_id vs Jira / Salesforce IDs

[← Index](./00-index.md)

## Three different identifiers

| ID | Who creates it | Purpose |
|----|----------------|---------|
| **Portal `case_id`** | **Server** (`find-or-create-for-error`) | Internal UUID grouping occurrences, logs, resolution, Kafka |
| **Jira issue key** (e.g. `PROJ-1234`) | **Connector Hub** after actionable ingest | Customer ITSM workflow, assignee, SLA |
| **Salesforce Case Id** | **Connector Hub** | Same for SF-centric tenants |

The **client never sends** portal `case_id` on Lane B (`POST /api/v1/errors`). It sends `error_id` + `error_instance_id`; ingestion returns server-assigned `case_id`.

## Why not use Jira/SF id as case_id?

1. **Timing** — Jira/SF tickets are created **asynchronously** after correlation/resolution; ingest must succeed offline.
2. **Multi-ITSM** — One portal case may sync to Jira *or* Salesforce per tenant config.
3. **Stable bucket** — Portal case is keyed by `(tenant, product, error_id)`, not by external ticket churn (reopen, link, migrate).

```mermaid
sequenceDiagram
  participant App as Product app
  participant Coll as log-collector
  participant Ing as Ingestion
  participant CM as Case management
  participant Hub as Connector Hub
  participant Jira

  App->>Coll: REPORT_ERROR(error_id)
  Coll->>Ing: POST /errors (no case_id)
  Ing->>CM: find-or-create-for-error
  CM-->>Ing: case_id (portal UUID)
  Ing-->>Coll: case_id, throttle, jira_url null
  Note over Hub,Jira: Later: resolution → Hub creates PROJ-1234
  Hub->>CM: external_tickets(case_id, jira_key)
```

## Lane A (log batches) today

`POST /api/v1/batches/upload` still accepts `case_id` in multipart for **log-only** uploads (agents, support portal). Future: optional `error_id` on batch upload so server can resolve `case_id` the same way.

## Response fields

| Field | When set |
|-------|----------|
| `case_id` | Always (server) |
| `jira_url` | When Connector Hub has linked ticket (future / POC: null) |
| `source_url` | When caller's `commit_sha` + `callsite` present and a server-side template matches `(tenant_id, product)` |
