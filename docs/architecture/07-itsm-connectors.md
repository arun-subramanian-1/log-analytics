# ITSM Connectors — Jira & Salesforce (Full Integration)

[← Index](./00-index.md)

Planned service: `services/connector-hub/` — async, idempotent, bidirectional sync with **Connector Hub** as the only integration point for other microservices.

---

## Architecture

```mermaid
flowchart TB
  subgraph portal [Portal microservices]
    Res[Resolution]
    CM[Case Management]
    KB[Knowledge Base]
  end

  Hub[Connector Hub Service]

  subgraph adapters [Adapters]
    JiraAd[Jira Adapter]
    SFAd[Salesforce Adapter]
  end

  subgraph external [Customer ITSM]
    JiraAPI[Jira Cloud / DC]
    SFAPI[Salesforce REST + Bulk]
  end

  Res --> Hub
  CM --> Hub
  KB --> Hub
  Hub --> JiraAd
  Hub --> SFAd
  JiraAd --> JiraAPI
  SFAd --> SFAPI
  JiraAPI -.->|webhooks| Hub
  SFAPI -.->|Platform Events| Hub
  Hub --> DLQ[(Kafka itsm.dlq)]
  Hub --> Audit[(audit_logs)]
```

---

## Authentication

### Jira

| Deployment | Auth | Secret storage |
|------------|------|----------------|
| **Cloud** | OAuth 2.0 (3LO) — authorization code + refresh | AWS Secrets Manager → External Secrets → K8s |
| **Data Center** | API token + service account | Same |

Scopes: `read:jira-work`, `write:jira-work`, `manage:jira-webhook`.

### Salesforce

| Flow | Use case |
|------|----------|
| **OAuth 2.0 JWT bearer** | Server-to-server (Connector Hub) |
| Connected App | Per-tenant installed package |

Secrets rotated via Secrets Manager; per-tenant credential rows in `itsm_connections` table.

---

## Outbound — Portal → ITSM

### Operations

| Operation | Jira API | Salesforce API |
|-----------|----------|----------------|
| Create ticket | `POST /rest/api/3/issue` | `POST /sobjects/Case` |
| Update fields | `PUT /rest/api/3/issue/{key}` | `PATCH /sobjects/Case/{id}` |
| Transition status | `POST /transitions` | Status picklist update |
| Add comment | `POST /comment` | `CaseComment` or FeedItem |
| Attach log excerpt | `POST /attachments` | `ContentVersion` + link |
| Link issues | `issueLink` | Parent Case relationship |

### Idempotency

```
idempotency_key = sha256(tenant_id + case_id + issue_id + operation)
```

- First call creates ticket; stores `external_key`, `external_url` in `external_tickets`.
- Retries update comment or skip if `If-Match` / If-None-Match semantics apply.

### Project routing (from ClientContext)

| ClientContext field | Jira routing | Salesforce routing |
|---------------------|--------------|-------------------|
| `product` | Project key `SUP`, `NET`, … | Record type / queue |
| `sku` | Component / label | `Product__c` |
| `environment` | Label `env-prod` | `Environment__c` |
| `severity` + policy | Priority mapping | `Priority` |

---

## Inbound — ITSM → Portal

### Jira webhooks

Endpoint: `POST /webhooks/jira/{tenant_id}`

| Event | Action in portal |
|-------|----------------|
| `jira:issue_updated` | Sync assignee, status → case/occurrence |
| `comment_created` | Append to case timeline (support reply) |
| `issuelink_created` | Store regression link |

**Security:** HMAC-SHA256 of body with webhook secret; reject if `timestamp` > 5 min skew. Dedupe on `webhookEventId` in Redis.

### Salesforce Platform Events / CDC

| Source | Action |
|--------|--------|
| `Case` update | Map status → case state machine |
| `Known_Issue__c` update | Sync `fixed_in_version` → KB |
| `CaseComment` | Timeline entry |

Subscribe via CometD or polling Bulk API 2.0 for batch catch-up.

---

## Bidirectional sync semantics

| Data | Source of truth |
|------|-----------------|
| Issue catalog, signatures, error_id maps | **Portal (KB)** |
| Occurrence counts, version policy outcome | **Portal** |
| Assignee, due date, SLA clock | **ITSM** |
| Customer-visible Case subject (SF) | **ITSM** (optional mirror from portal) |
| Playbook text | **Portal** (push summary as comment) |

**Conflict resolution:**

- Scalar fields: last-writer-wins with `updated_at` comparison.
- **Status transitions:** ITSM → portal only through mapped state machine (no direct portal overwrite of Jira workflow).
- **fixed_in_version:** KB change pushes to ITSM; ITSM edit to custom field triggers webhook → KB confirm or reject.

```mermaid
stateDiagram-v2
  [*] --> open
  open --> analyzing: logs ingested
  analyzing --> resolved: playbook matched
  analyzing --> needs_collection: diagnostic
  resolved --> escalated: ITSM priority raised
  escalated --> closed: ITSM Done + portal confirm
  resolved --> closed: auto-close TTL
```

---

## Field mapping matrix

| Portal field | Jira field | Salesforce field |
|--------------|------------|------------------|
| `Case.id` | custom `portal_case_id` | `Portal_Case_Id__c` |
| `Case.title` | `summary` | `Subject` |
| `Issue.issue_id` | label + Epic link | `Known_Issue__r` |
| `Issue.title` | Epic name / label | `Known_Issue__c.Name` |
| `Occurrence.id` | comment body | Child `Occurrence__c` |
| `FailureSignature.signature_hash` | label | `Signature_Hash__c` |
| `error_id` | label `error_id:…` | `Error_Id__c` |
| `ClientContext.product` | project routing | `Product__c` |
| `ClientContext.version` | Affects Version / Fix Version | `Affected_Version__c`, `Fixed_In_Version__c` |
| `ClientContext.sku` | Component | `SKU__c` |
| `ClientContext.license_id` | label (hashed) | `License_Id__c` |
| `ClientContext.device_id` | custom field | `AssetId` lookup |
| `severity` | Priority | Priority |
| `policy_outcome` | label | `Policy_Outcome__c` |
| S3 artifact URI | attachment | `ContentVersion` |
| `source_url` (from ingest response) | comment / remote link | Custom URL field |
| `linked_issue_key` (regression) | `issueLink` | Parent Case relationship |

---

## Event-driven integration

```mermaid
flowchart LR
  Res[resolution.matched] --> Hub
  Diag[diagnostic.requested] --> Hub
  Reg[regression.detected] --> Hub
  Hub --> Out[Outbound adapter call]
  Out -->|success| Audit
  Out -->|failure| DLQ
  DLQ --> Retry[Retry worker]
```

**Kafka topics:**

| Topic | Producer | Consumer |
|-------|----------|----------|
| `itsm.ticket.requested` | Resolution, Case Mgmt | Connector Hub |
| `itsm.ticket.updated` | Connector Hub | Case Mgmt |
| `itsm.webhook.received` | Ingest (HTTP) | Connector Hub |
| `itsm.dlq` | Connector Hub | Ops / retry |

---

## Operations

| Concern | Implementation |
|---------|----------------|
| Rate limiting | Token bucket per tenant per adapter (Jira 10 rps default) |
| Circuit breaker | Open after 5 failures / 30s; half-open probe |
| Health | `GET /health` per adapter + last successful sync timestamp |
| Backfill | Batch job: `external_tickets` where `sync_status=stale` |
| Observability | `itsm_sync_lag_seconds`, `itsm_dlq_depth`, `itsm_api_errors` |

---

## Sequence — actionable occurrence → Jira

```mermaid
sequenceDiagram
  participant Res as Resolution
  participant Ver as VersionPolicy
  participant Hub as ConnectorHub
  participant Jira as Jira Cloud
  participant CM as CaseManagement

  Res->>Ver: evaluate(version=1.4, fixed_in=1.5)
  Ver-->>Res: actionable
  Res->>Hub: CreateOrUpdateTicket(case, issue, context)
  Hub->>Jira: POST /issue + labels
  Jira-->>Hub: PROJ-1234
  Hub->>CM: INSERT external_tickets
  Hub-->>Res: linked
```

---

## Sequence — inbound Jira transition

```mermaid
sequenceDiagram
  participant Jira
  participant Hub as ConnectorHub
  participant CM as CaseManagement

  Jira->>Hub: webhook issue_updated Done
  Hub->>Hub: Verify HMAC + dedupe
  Hub->>CM: PATCH case status=closed
  Hub->>CM: audit_log sync_from_jira
```

---

## Planned repository layout

```
services/connector-hub/
  app/
    main.py              # FastAPI: webhooks + internal API
    adapters/
      jira.py
      salesforce.py
    sync/
      outbound_worker.py
      inbound_worker.py
  requirements.txt
  Dockerfile
```

---

## Next

- [09-use-cases.md](./09-use-cases.md)
- [02-client-context-and-ingestion.md](./02-client-context-and-ingestion.md) — fields that drive routing
