# Correlation — Pattern Identification & Labeling

[← Index](./00-index.md)

Correlation turns events into **signatures** (Lane A), honors **error_id** (Lane B), attaches **issue labels**, and indexes timelines for search.

---

## Pipeline

```mermaid
flowchart TB
  Parsed[log.batch.parsed] --> Enrich[Source map enrichment]
  ErrorR[client.error.received] --> DirectMap[error_id to Issue lookup]
  Enrich --> Index[OpenSearch index]
  Index --> Cluster[Event clustering]
  Cluster --> SigBuild[Build FailureSignature]
  SigBuild --> Label{Known in KB?}
  DirectMap --> Label
  Label -->|yes| Issue[Attach issue_id]
  Label -->|no| NewCand[Candidate new issue]
  Issue --> Emit[log.correlated]
  NewCand --> Emit
```

---

## Lane A — Signature construction

```mermaid
flowchart LR
  Errors[ERROR and FATAL events] --> Primary[Select primary event]
  Primary --> Hash["hash(error_code : module : message_prefix)"]
  Hash --> Sig[signature_hash]
  Primary --> Stack[Stack top frame]
  Stack --> Src[source_file : line]
  Src --> Sig
```

**Pattern types:**

| Type | Detection | Example issue |
|------|-----------|---------------|
| Exact code | `error_code` match | `ISSUE-AUTH-TIMEOUT` |
| Module family | same `module` + similar message | `ISSUE-DB-LAYER` |
| Stack hotspot | same `source_file:line` | `ISSUE-TOKEN-VALIDATOR-142` |
| Burst | rate > threshold | `ISSUE-LOGIN-STORM` |
| Regression | after `fixed_in_version` | `ISSUE-REGRESSION` |

---

## Lane B — Client error_id

When `error_id` is present, **skip signature hashing** for bucket assignment:

1. Lookup `error_id_issue_map` in KB.
2. If hit → attach `issue_id`, confidence = 1.0 (configurable downgrade if logs contradict).
3. If miss → `candidate_issue` queue for KB admin; still parse attachments for timeline.
4. Optional: verify logs contain matching `error_code` — if mismatch, flag `confidence_reduced` and open diagnostic.

```mermaid
flowchart LR
  Report[ClientErrorReport] --> Lookup{error_id in KB?}
  Lookup -->|yes| Issue[issue_id]
  Lookup -->|no| Candidate[New candidate]
  Attach[Parse attachments] --> Timeline[OpenSearch timeline]
  Timeline --> Validate{Log agrees with error_id?}
  Validate -->|no| Flag[Lower confidence + diagnostic]
```

---

## Lane A + B merge on same case

If the same case receives both a log-derived `signature_hash` and a client `error_id`:

```mermaid
flowchart TB
  Sig[signature_hash AUTH_TIMEOUT] --> MapA[signature_issue_map]
  Eid[error_id AUTH_TIMEOUT.LOGIN.V1] --> MapB[error_id_issue_map]
  MapA --> Issue[ISSUE-1042]
  MapB --> Issue
  Issue --> Single[Single Jira ticket + highest confidence]
```

KB maintains explicit links: `error_id` ↔ `signature_hash` ↔ `issue_id`.

---

## Correlation improvements (roadmap)

Beyond basic `error_code + module + message_prefix` hashing:

### 1. kNN on message embeddings

- Index `message_embedding` (768-d) in OpenSearch `knn_vector`.
- Embed with sentence model at parse time.
- Merge near-duplicates that differ only in PII/session IDs.
- **Benefit:** fewer duplicate issues in KB.

### 2. Stack-frame normalization

- Strip line numbers, memory addresses, anonymous lambdas.
- Group on `exception_type + top_in_app_frame`.
- **Benefit:** stable signatures across builds.

### 3. Co-occurrence mining

- Events within ±30s across modules → composite signature `DB_RETRY+AUTH_TIMEOUT`.
- **Benefit:** root-cause chains vs symptoms.

### 4. Burst and rate detection

- Sliding window per `(signature_or_error_id, version, tenant, sku)`.
- Alert when rate > 3× baseline → `ISSUE-OUTBREAK` label.
- **Benefit:** proactive support before ticket flood.

### 5. Cross-tenant private clustering (optional)

- Share **hash-only** signatures across tenants (opt-in).
- Detect industry-wide spikes without sharing PII.
- **Benefit:** early warning for bad releases.

### 6. Source-map expansion

- `build_hash` / `commit_sha` from ClientContext → PDB/dSYM/JS maps in S3.
- Resolve native and managed frames before signature hash.
- **Benefit:** dev-quality grouping for desktop apps.

### 7. Client-context joins

- Slice by `sku`, `release_channel`, `locale`, `layout`.
- Example: issue only on `sku=enterprise` + `release_channel=beta`.
- **Benefit:** edition-specific playbooks and suppression (see UC-7).

### 8. Feedback loop

- When support closes case as "correct resolution", strengthen `signature_issue_map` / `error_id_issue_map`.
- Track precision/recall per issue in metrics dashboard.

---

## Issue labeling (KB)

```mermaid
erDiagram
  Issue ||--o{ SignatureMapping : has
  Issue ||--o{ ErrorIdMapping : has
  Issue ||--o{ Playbook : resolved_by
```

---

## Next

- [06-resolution-and-version-policy.md](./06-resolution-and-version-policy.md)
- [08-sentry-like-extension.md](./08-sentry-like-extension.md)
