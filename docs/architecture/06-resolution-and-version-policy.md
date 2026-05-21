# Resolution & Version Policy

[← Index](./00-index.md)

> **POC vs design:** Version policy gate and `fixed_in_version` matching are **documented here** but **not fully wired** in `services/resolution/` today. Case `status=resolved` means **playbook matched** (confidence ≥ 0.70), not Jira Done. Who sees what (analyst vs end user, Jira outbound-only) — [07-itsm-connectors.md § Repository POC](./07-itsm-connectors.md#repository-poc--who-sees-what-canonical).

---

## Resolution flow

```mermaid
flowchart TB
  Correlated[log.correlated] --> Gate{Version policy}
  Gate -->|suppressed| CountOnly[Count occurrence only]
  Gate -->|actionable| Match[Tier1 Rule match]
  Match -->|hit| Playbook[Return playbook]
  Match -->|miss| Tier2[Tier2 Similar cases]
  Tier2 -->|hit| Playbook
  Tier2 -->|miss| Diagnostic[Diagnostic / collection]

  Playbook --> CaseUpdate[case status = resolved]
  Playbook --> Notify[Analyst SSE POC / in-app planned]
  Playbook --> ITSM{ITSM linked?}
  ITSM -->|yes| SyncComment[Outbound Jira ensure POC]
```

Lane B with known `error_id` typically hits Tier1 immediately (KB direct map).

**Regression after fix:** If `error_id` was marked fixed in version X but recurs in >= X with fix deployed, version policy escalates and Connector Hub creates a **new** ticket linked to the previous issue (see [14-regression-and-source-tracking.md](./14-regression-and-source-tracking.md)).

---

## Tier 1 — deterministic rules

```mermaid
flowchart LR
  Sig[Signature or error_id] --> Rules[JSONLogic / CEL]
  Ctx[ClientContext version sku] --> Rules
  Rules --> PB[playbook_id]
```

Rules may scope by `sku`, `release_channel`, `product` from ClientContext.

---

## Tier 2 — similarity

```mermaid
sequenceDiagram
  participant Res as ResolutionService
  participant OS as OpenSearch
  participant KB as Knowledge Base

  Res->>OS: kNN on message_embedding + filters
  OS-->>Res: Top N similar closed cases
  Res->>KB: Load winning playbook
```

---

## Version semantics

| Field | Meaning | Set by |
|-------|---------|--------|
| `observed_version` | `client_context.version` on every report/batch | Client |
| `affected_versions` | **List** of distinct `observed_version`s ever seen for this Issue | Derived (set-union job) |
| `fixed_in_version` | First release that contains the fix | KB curator |
| `deployed_fix_at` | Per-device timestamp when fix shipped | Agent telemetry |
| `suspected_introduced_in_version` | Curator's best guess, optional, never drives policy | KB curator |

> `affected_versions` is the **honest, evidence-driven** record: every time a new `observed_version` arrives for an Issue, it is added to the set. Range checks ("is this version known affected?") use this list. Releases with no fix yet appear in `affected_versions \ {fixed_in_version}`.

---

## Decision matrix (1.4 vs 1.5)

```mermaid
flowchart TB
  Occ[New occurrence] --> Compare{observed vs fixed_in}
  Compare -->|observed less than fixed_in| Legacy[1.4 ACTIONABLE]
  Compare -->|observed gte fixed_in| PostFix[1.5+ path]
  PostFix --> Rollout{Fix deployed on device?}
  Rollout -->|no| Pending[pending_upgrade count only]
  Rollout -->|yes| Regress{Same signature or error_id?}
  Regress -->|yes| Regression[REGRESSION escalate]
  Regress -->|no| Noise[benign_duplicate]
```

| observed | fixed_in | fix deployed? | Action | affected_versions update |
|----------|----------|---------------|--------|--------------------------|
| 1.4.x | 1.5.0 | n/a | Actionable + ITSM | add `1.4.x` |
| 1.5.0 | 1.5.0 | no | Count only (pending upgrade) | add `1.5.0` |
| 1.5.0 | 1.5.0 | yes, same bucket | **Regression** — escalate, new ticket | add `1.5.0`, mark regression |
| 1.5.1 | 1.5.0 | yes, no bucket | Benign / closed | no change |

---

## Occurrence state machine

```mermaid
stateDiagram-v2
  [*] --> detected
  detected --> actionable
  detected --> suppressed
  detected --> regression
  actionable --> resolved
  actionable --> escalated
  suppressed --> archived
  regression --> escalated
  resolved --> [*]
  escalated --> [*]
```

---

## SKU-scoped policy

Issues may define `sku_scope: ["enterprise"]`. Occurrences from `sku=pro` are **suppressed** for customer UI but counted internally (UC-7).

---

## Next

- [07-itsm-connectors.md](./07-itsm-connectors.md)
- [09-use-cases.md](./09-use-cases.md) — UC-4, UC-7
