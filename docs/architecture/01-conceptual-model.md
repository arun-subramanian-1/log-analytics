# Conceptual Model

[← Index](./00-index.md)

---

## Glossary

| Concept | Definition |
|---------|------------|
| **ClientContext** | Metadata block on every ingest: product, version, date, sku, license_id, etc. |
| **NormalizedEvent** | Canonical log record after parsing (same schema regardless of OS/format). |
| **FailureSignature** | Server-derived fingerprint (`error_code` + `module` + message pattern + optional stack). Used in **Lane A**. |
| **error_id** | Client-declared bucket key (e.g. `AUTH_TIMEOUT.LOGIN.V1`). Authoritative in **Lane B**. |
| **Issue** | Curated KB entity: `ISSUE-1042` = "AUTH_TIMEOUT during token refresh". Maps to signatures and/or error_ids. |
| **Occurrence** | One detection of a problem on a case/device at a point in time, with version policy outcome. |
| **Resolution / Playbook** | Customer-facing fix steps tied to an issue. |
| **ITSM ticket** | External Jira issue or Salesforce Case linked to portal case + issue. |
| **Version policy** | Rules for actionable vs suppressed vs regression using `observed_version` vs `fixed_in_version`. |
| **affected_versions** | List of `client_context.version` values where this issue has actually been observed. Derived from occurrences, **not** declared up-front. |

---

## Entity relationships

```mermaid
erDiagram
  ClientContext ||--o{ LogBatch : accompanies
  ClientContext ||--o{ ClientErrorReport : accompanies
  LogBatch ||--o{ NormalizedEvent : produces
  ClientErrorReport ||--o| NormalizedEvent : optional_context
  NormalizedEvent }o--|| FailureSignature : derives_lane_a
  ClientErrorReport }o--|| ErrorIdMapping : derives_lane_b
  FailureSignature }o--o{ Issue : maps_via
  ErrorIdMapping }o--o{ Issue : maps_via
  Issue ||--o{ Playbook : resolved_by
  Issue ||--o{ Occurrence : has
  Occurrence }o--|| Case : belongs_to
  Case ||--o{ ExternalTicket : links_to
  Device ||--o{ Case : reports
```

---

## Issue registry (Knowledge Base)

```mermaid
erDiagram
  Issue ||--o{ SignatureMapping : lane_a
  Issue ||--o{ ErrorIdMapping : lane_b
  Issue ||--o{ Playbook : resolved_by
  Issue {
    string issue_id PK
    string title
    string severity
    string fixed_in_version
    json affected_versions
    string status
    json sku_scope
  }
  SignatureMapping {
    string signature_hash
    string issue_id FK
  }
  ErrorIdMapping {
    string error_id
    string issue_id FK
  }
  FailureSignature {
    string signature_hash PK
    string error_code
    string module
    string message_pattern
  }
```

---

### Why `affected_versions` (list) and not `introduced_in_version` (single semver)

> Previous drafts had `introduced_in_version`. That field implies **knowledge we usually do not have**: the precise build that first shipped the bug. In practice the portal only ever sees:
>
> - a stream of **occurrences** carrying `client_context.version` (the *observed* version), and
> - a single curator-edited `fixed_in_version` (the build with the fix).
>
> `affected_versions: list[semver]` is **derived** from the occurrence stream — every new `observed_version` we see for an Issue is added (set-union). It is honest data, surfaces regressions, and supports range queries like "show me everything broken on `1.4.x`" without claiming we know when the bug was introduced.

| Field | Source of truth | Update path |
|-------|-----------------|-------------|
| `affected_versions` | **Derived** from `Occurrence.observed_version` (set-union over time) | Background job after each `client.error.received` / `log.correlated` |
| `fixed_in_version` | KB curator | Manual edit when a release ships the fix |
| `observed_version` | `client_context.version` on the report/batch | Set at ingest |
| `deployed_fix_at` | Agent telemetry per device | Optional |

If a curator wants to record their best guess at when the bug was introduced, that lives on a separate optional field (`suspected_introduced_in_version`) and **never** drives policy.

---

## Lane comparison

| Aspect | Lane A (log streaming) | Lane B (client error_id) |
|--------|------------------------|---------------------------|
| Primary input | Raw / EVTX / unified log files | JSON envelope + attachments |
| Bucket ID | `FailureSignature.signature_hash` | `error_id` from client |
| Trust | Server infers from logs | Client declares; logs validate context |
| Upload vs processing | Upload returns after S3 + Kafka; parse/correlate offline | `POST /errors` is synchronous for case + throttle; logs optional async |
| Typical time to resolution | ~2–8 s (worker pipeline) | Sub-second on error declare |
| Best for | Legacy builds, OS-level failures | Instrumented desktop/service apps |

---

## Next

- [02-client-context-and-ingestion.md](./02-client-context-and-ingestion.md) — required fields on every report
- [08-sentry-like-extension.md](./08-sentry-like-extension.md) — Lane B detail
