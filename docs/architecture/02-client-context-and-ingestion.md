# Client Context & Ingestion

[← Index](./00-index.md)

Every ingest — **Lane A** (log batch) or **Lane B** (client error report) — carries a canonical **ClientContext** block. This drives bucketing, version policy, SKU-scoped suppression, and ITSM routing.

---

## ClientContext schema

### Required

| Field | Type | Example | Purpose |
|-------|------|---------|---------|
| `tenant_id` | string | `acme-corp` | Multi-tenant isolation (RLS, S3 prefix) |
| `product` | string | `cortex-agent` | Product line routing, Jira project key |
| `version` | semver | `1.5.0` | Version policy, affects/fix versions in ITSM |
| `event_time` | ISO-8601 | `2024-02-20T14:32:01Z` | Timeline ordering (client clock; server validates skew) |

Alias: clients may send `date` — normalized server-side to `event_time`.

### Strongly recommended

| Field | Type | Example | Purpose |
|-------|------|---------|---------|
| `sku` | string | `enterprise` | Edition-specific issues, suppression scope |
| `license_id` | string | `LIC-9f3a-…` | Entitlement, support tier, audit |
| `install_id` | UUID | per-install stable ID | Cohort across upgrades |
| `device_id` | string | installer-generated UUID, persisted in install profile | Device fleet, command poll, throttle dimension, cross-lane case join |
| `os` | enum | `windows`, `macos` | Parser hints, Asset mapping in SF |
| `os_version` | string | `10.0.22631` | Environment matrix |
| `arch` | string | `x64`, `arm64` | Platform-specific regressions |
| `locale` | string | `en-US` | Locale-specific bugs |
| `region` | string | `us-west` | Geo cohort (not raw IP) |
| `environment` | string | `prod`, `pilot`, `qa` | Non-prod suppression |
| `release_channel` | string | `stable`, `beta`, `canary` | Channel-specific KB rules |
| `build_hash` | string | `a1b2c3d` | Symbolication, source map lookup |
| `commit_sha` | string | git SHA | Dev ↔ support linkage; `source_url` in error response |
| `layout` | string | `desktop`, `kiosk`, `vdi` | UI/workspace mode |
| `tags` | map[string]string | `{"dc":"us-1"}` | Tenant custom dimensions |

### Server-derived (do not require from client)

| Field | Source |
|-------|--------|
| `customer_segment` | CRM / license API lookup from `license_id` |
| `ingested_at` | Ingestion service clock |
| `batch_id` / `report_id` | Server UUID |

---

## Example envelope (Lane B)

```json
{
  "client_context": {
    "tenant_id": "acme-corp",
    "product": "cortex-agent",
    "version": "1.5.0",
    "event_time": "2024-02-20T14:32:01Z",
    "sku": "enterprise",
    "license_id": "LIC-9f3a-001",
    "install_id": "550e8400-e29b-41d4-a716-446655440000",
    "device_id": "dev-abc123",
    "os": "windows",
    "os_version": "10.0.22631",
    "arch": "x64",
    "locale": "en-US",
    "environment": "prod",
    "release_channel": "stable",
    "build_hash": "a1b2c3d",
    "layout": "desktop",
    "tags": { "datacenter": "us-1" }
  },
  "error_id": "AUTH_TIMEOUT.LOGIN.V1",
  "severity": "error",
  "message": "Token validation timed out",
  "idempotency_key": "evt-7f2a-…"
}
```

---

## Ingest architecture

```mermaid
flowchart TB
  subgraph clients [Clients]
    Agent[Desktop Agent]
    SDK[App SDK]
    Support[Support Upload UI]
  end

  subgraph api [Ingestion Service]
    BatchAPI["POST /api/v1/batches/upload"]
    ErrorAPI["POST /api/v1/errors"]
    AttachAPI["POST /api/v1/errors/{id}/attachments"]
  end

  subgraph stores [Immediate persistence]
    S3raw[(S3 raw-logs)]
    S3att[(S3 attachments)]
    Redis[(Redis idempotency)]
    Kafka[(Kafka events)]
  end

  Agent -->|Lane A + ClientContext headers/body| BatchAPI
  Support --> BatchAPI
  SDK --> ErrorAPI
  SDK --> AttachAPI
  BatchAPI --> S3raw
  BatchAPI --> Kafka
  ErrorAPI --> Kafka
  AttachAPI --> S3att
  BatchAPI --> Redis
  ErrorAPI --> Redis
```

---

## API sketch

### Lane A — Log batch (existing, extended)

`POST /api/v1/batches/upload` (multipart)

| Part / header | Content |
|---------------|---------|
| `file` | Log file(s) |
| `case_id` | Portal case |
| `log_type` | `raw_text`, `windows_event`, `macos_unified` |
| `X-Tenant-ID` or body | `client_context` JSON |

**Flow:** S3 write → `LogBatchReceived` Kafka → parsers → correlation derives `signature_hash`.

### Lane B — Client error report

`POST /api/v1/errors` (JSON) — **no client `case_id`**

| Field | Required |
|-------|----------|
| `client_context` | yes (in body or header) |
| `report.error_id` | yes |
| `report.error_instance_id` | recommended |
| `report.severity`, `report.message` | yes |
| `report.callsite` | recommended (`file`, `line`, `function`) |
| `report.idempotency_key` | yes |

**Response:** `case_id` (server), `throttle`, `source_url`, `jira_url` (null in POC).

**Flow:** `find-or-create-for-error` → throttle check → `ClientErrorDeclared` or `ClientErrorCounted` → resolution / ITSM.

---

## How `commit_sha` and `source_url` are produced

`commit_sha` identifies the calling product binary. The product app captures it at compile time (`target_compile_definitions PORTAL_PRODUCT_COMMIT_SHA=...`), registers it once via `log_collector_lib::init(ProductIdentity{...})`, and the lib writes `caller_commit_sha` into the trigger file. The collector forwards it as `ClientContext.commit_sha`.

`source_url` is rendered server-side. Ingestion loads `services/ingestion/config/source_url_templates.yaml`, picks the most-specific `(tenant_id, product)` match, and renders the URL from `commit_sha` + `report.callsite`.

```
product app  -- compile-time -->  log_collector_lib::init({sha,...})
                                          |
                                          v
                              trigger file: caller_commit_sha=...
                                          |
                                          v
                            log-collector reads trigger
                                          |
                                          v
                ClientContext { commit_sha, callsite } --> POST /api/v1/errors
                                          |
                                          v
        ingestion: resolve_source_url(tenant_id, product, commit_sha, callsite)
                       └─ loads source_url_templates.yaml
                       └─ picks most-specific (tenant, product) match
                       └─ renders → response.source_url
```

---

## ClientContext in Lane A vs Lane B

| Use | Lane A | Lane B |
|-----|--------|--------|
| Version policy | `client_context.version` | same |
| SKU suppression | `sku`, `release_channel` | same |
| Jira project routing | `product`, `sku` | same |
| Correlation cohorts | Join on `install_id`, `license_id` | same |
| Bucket ID | **Derived** from logs | **`error_id`** from client |

---

## Reverse-payload (implemented POC)

When `reverse_payloads.yaml` matches, ingestion returns `reverse_payload_url` pointing to `GET /api/v1/reverse-payload-manifests/{id}`. Collector verifies **Ed25519** signature before running allowlisted commands.

## Portal case_id

Server-assigned — not Jira/SF. See [15-case-id-vs-itsm-ids.md](./15-case-id-vs-itsm-ids.md).

See [03-storage-and-retention.md](./03-storage-and-retention.md) for path conventions.

---

## Next

- [08-sentry-like-extension.md](./08-sentry-like-extension.md) — Lane B trust model
- [04-parsing.md](./04-parsing.md) — how attachments are parsed
