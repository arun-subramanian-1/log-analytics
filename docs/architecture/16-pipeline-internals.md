# Pipeline internals — parser, normalized event, correlation, signature builder, resolution

[← Index](./00-index.md)

This doc explains **how** each Lane A pipeline stage is built. For the public flow chart see [00-index.md](./00-index.md); for KB content see [17-knowledge-base.md](./17-knowledge-base.md).

```mermaid
flowchart LR
  Upload[POST /api/v1/batches/upload] --> S3[(S3 portal-raw-logs)]
  Upload --> K1[(Kafka log.batch.received)]
  K1 --> P[parser-worker]
  P --> NE[NormalizedEvent stream]
  P --> K2[(Kafka log.batch.parsed)]
  K2 --> C[correlation-worker]
  C --> OS[(OpenSearch events-tenant)]
  C --> SB[SignatureBuilder]
  SB --> K3[(Kafka log.correlated)]
  K3 --> R[resolution-worker]
  R -->|hit| K4[(Kafka resolution.matched)]
  R -->|miss| K5[(Kafka diagnostic.requested)]
  R --> KB[knowledge-base]
  K4 --> Notify[notification SSE]
  K4 --> CH[connector-hub Jira]
```

Each worker is an independent Kafka consumer group — restartable, idempotent at the event-id level, scaled horizontally by partitions.

---

## 1. Parser worker

**Code:** [`services/parser/app/worker.py`](../../services/parser/app/worker.py) · parsers in [`services/parser/app/parsers/`](../../services/parser/app/parsers/)

**Container:** `parser-worker` (`docker-compose.apps.yml`) · consumer group `parser-worker`.

### What it consumes

`log.batch.received` — the `LogBatchReceivedEvent` published by `ingestion` after the multipart upload writes to S3:

```python
class LogBatchMetadata(BaseModel):
    batch_id: str
    case_id: str
    tenant_id: str
    log_types: list[LogType]       # raw_text | windows_event | macos_unified
    s3_uri: str                    # s3://portal-raw-logs/<tenant>/raw/<case>/<batch>
    checksum: str
    client_context: Optional[ClientContext]
```

### Steps (per message)

```mermaid
sequenceDiagram
  participant K as Kafka log.batch.received
  participant W as parser-worker
  participant S3 as S3 portal-raw-logs
  participant Reg as ParserRegistry (Strategy)
  participant Out as Kafka log.batch.parsed

  K->>W: LogBatchReceivedEvent
  W->>S3: download_bytes(bucket, key)
  W->>Reg: parse(log_type, content, batch_id, case_id, tenant_id)
  loop For each registered LogType
    Reg->>Reg: parse_raw_text / parse_windows_event_json / parse_macos_unified
  end
  Reg-->>W: list[NormalizedEvent]
  W->>Out: LogBatchParsedEvent { events, event_count }
```

Implementation highlights:

- **`ParserRegistry`** ([`parsers/registry.py`](../../services/parser/app/parsers/registry.py)) is the Strategy + Registry pattern. Adding a new format = write a function and `reg.register(LogType.X, parse_x)`. Correlation never branches on OS.
- **`download_bytes`** uses `boto3` with `AWS_ENDPOINT_URL` so LocalStack and real S3 are transparent.
- **Idempotency** — `batch_id` is the natural key; re-processing produces the same `NormalizedEvent.event_id` only when the parser is deterministic (raw-text uses `uuid4()` today — see "Improvements" below).

### Per-format parsers

| Format | File | Extraction strategy |
|--------|------|---------------------|
| **raw_text** | [`raw_text.py`](../../services/parser/app/parsers/raw_text.py) | Line-oriented buffer flushed on blank line or new timestamp. Regexes pull `timestamp`, `level`, `error_code=`, `module=`, `at File.cls(File:line)` stack frames. Multi-line stacks become `structured_fields.stack_lines`. |
| **windows_event** | [`windows_event.py`](../../services/parser/app/parsers/windows_event.py) | Expects JSONL (`Get-WinEvent ... | ConvertTo-Json`). `EventID → error_code`, `ProviderName → component`, integer `Level → INFO/ERROR/WARN`. Full record preserved in `structured_fields`. |
| **macos_unified** | [`macos_unified.py`](../../services/parser/app/parsers/macos_unified.py) | `log show --style json` output (array or NDJSON). `subsystem → component`, `messageType → level`, `eventMessage → message`. |

All formats converge on a single Pydantic model.

### Improvements (roadmap)

1. **Deterministic `event_id`** — `sha256(batch_id + sequence_no)` so retries do not duplicate events in OpenSearch.
2. **Stack-frame symbolication** — fetch dSYM/PDB/source-map from `portal-source-maps` keyed on `build_hash` from `ClientContext`, resolve frames before publishing.
3. **PII redaction** — pattern-pass before publish (email, IP v4, MRN).
4. **Backpressure** — current worker is synchronous per message; switch to bounded async pool when batches exceed ~10 MB.

---

## 2. NormalizedEvent

**Model:** [`packages/shared-python/src/portal_shared/models.py`](../../packages/shared-python/src/portal_shared/models.py) → `class NormalizedEvent`.

This is the **only** record type correlation, search, KB, and the UI know about. Adding a new log format never touches downstream code.

```python
class NormalizedEvent(BaseModel):
    event_id: str            # UUID, used as OpenSearch _id
    batch_id: str            # join back to LogBatch row in Postgres
    case_id: str             # join to case detail
    tenant_id: str           # multi-tenant prefix on OpenSearch index
    timestamp: datetime      # parsed from line, fallback = ingest time
    level: str               # DEBUG | INFO | WARN | ERROR | FATAL
    component: Optional[str] # subsystem / ProviderName / module
    message: str             # raw message, truncated to 4000 chars
    error_code: Optional[str]
    module: Optional[str]
    source_file: Optional[str]
    source_line: Optional[int]
    structured_fields: dict[str, Any]  # full original record, stack_lines, etc.
    raw_pointer: Optional[str]         # offset into S3 object for "show full line"
```

### Why it looks the way it does

| Field | Why it exists |
|-------|---------------|
| `error_code`, `module` | Primary inputs to the signature builder; KB lookup keys |
| `level` | Filters out INFO noise; only ERROR / FATAL feed signature builder |
| `source_file:line` | Lets the KB jump from log → source URL → git blame (see `compute_source_url` in `ingestion/app/throttling.py`) |
| `structured_fields` | Preserves the original record for forensic queries without re-parsing |
| `raw_pointer` | When set, "Show full log line" in the UI fetches the S3 object and seeks to the byte offset |

### Where it lives at rest

| Store | Why | Retention |
|-------|-----|-----------|
| S3 `portal-raw-logs` | Original uploaded file (compliance, re-parse) | 90 d hot, snapshot to Glacier |
| OpenSearch `events-{tenant}` | Searchable timeline, kNN | 30 d hot |
| Postgres `log_batches` | Pointer + metadata (no per-event row) | Same lifecycle as case |

The **case detail UI** reads from OpenSearch (via BFF `app/timeline.py`).

---

## 3. Correlation service & signature builder

**Code:** [`services/correlation/app/worker.py`](../../services/correlation/app/worker.py) · Kafka topic `log.batch.parsed`.

```mermaid
sequenceDiagram
  participant K as Kafka log.batch.parsed
  participant C as correlation-worker
  participant KB as knowledge-base
  participant OS as OpenSearch
  participant Out as Kafka log.correlated + failure.signature.detected
  participant CM as case-management

  K->>C: LogBatchParsedEvent { events[] }
  loop For every event
    C->>KB: GET /source-maps/resolve?error_code&module
    KB-->>C: { source_file, source_line }
    C->>OS: PUT events-{tenant}/_doc/{event_id}
  end
  C->>C: _build_signature(events)
  alt ERROR or FATAL present
    C->>Out: LogCorrelatedEvent + FailureSignatureDetectedEvent
  else only INFO/WARN
    C->>Out: LogCorrelatedEvent (no signatures[])
  end
  C->>CM: PATCH /cases/{case_id}/status?status=analyzing
```

### Source-map enrichment

`_enrich_source_map(event)` (correlation/worker.py:70) calls **knowledge-base** when a parsed event has no `source_file`. KB has a small table `source_maps`:

```python
_source_maps = {
  "AUTH_TIMEOUT:AuthService": {"source_file": "TokenValidator.java", "source_line": 142},
  "DB_CONN_REFUSED:DataLayer": {"source_file": "ConnectionPool.java", "source_line": 67},
}
```

Production version: derive from `build_hash` → `s3://portal-source-maps/{product}/{build_hash}/` (PDB/dSYM/JS map). For Lane B the source URL is already computed in ingestion via `resolve_source_url`, using `client_context.commit_sha` (caller's SHA from the trigger file) and a server-side per-(tenant, product) URL template — see [14-regression-and-source-tracking.md](./14-regression-and-source-tracking.md).

### Indexing into OpenSearch

```python
def _index_name(tenant_id): return f"{settings.opensearch_index_prefix}-{tenant_id}"
```

Index template is created on first write (`_ensure_index`) with explicit mappings for `timestamp`, `level`, `error_code`, `module`, `case_id`. **No PII fields** are mapped explicitly — they live inside `structured_fields` as raw text.

> **POC limitation:** every event creates a unique doc; we do not roll over to monthly indices yet. Production: `events-{tenant}-{yyyyMM}` with ILM.

### Signature builder

```python
def _build_signature(events):
    errors = [e for e in events if e.level in ("ERROR", "FATAL")]
    if not errors:
        return None
    primary = errors[0]
    sig_input = f"{primary.error_code}:{primary.module}:{primary.message[:200]}"
    sig_hash = sha256(sig_input.encode()).hexdigest()[:16]
    return FailureSignature(
        signature_hash=sig_hash,
        error_code=primary.error_code,
        module=primary.module,
        message_pattern=primary.message[:200],
        confidence=0.85 if primary.error_code else 0.6,
        event_ids=[e.event_id for e in errors[:10]],
    )
```

**Bucket key:** `sha256(error_code : module : message_prefix)`. Truncated to 16 chars — short enough for Kafka keys, long enough that collisions are vanishingly rare for a single tenant.

**Confidence heuristic:**

| Has `error_code`? | Confidence |
|--------------------|-----------|
| Yes (well-instrumented app) | 0.85 |
| No (heuristic on message regex) | 0.60 |

Resolution only acts on `confidence ≥ 0.70` (`CONFIDENCE_THRESHOLD` in [`services/resolution/app/chain.py`](../../services/resolution/app/chain.py)). Below the threshold → diagnostic agent.

### Roadmap (see [05-correlation.md](./05-correlation.md))

| Improvement | Effect |
|-------------|--------|
| kNN on `message_embedding` (`knn_vector` 768-d, sentence-transformers) | Merge near-duplicates that only differ in PII, IDs |
| Stack-frame normalization | Strip addresses + line numbers → stable across builds |
| Co-occurrence mining (sliding window) | Detect `DB_RETRY → AUTH_TIMEOUT` causal chains |
| Burst detection per `(signature, version, sku)` | `ISSUE-OUTBREAK` proactive label before ticket flood |
| Feedback loop (support-closed-as-correct) | Strengthen `signature ↔ issue` mapping in KB |

---

## 4. Resolution service

**Code:** [`services/resolution/app/worker.py`](../../services/resolution/app/worker.py), [`chain.py`](../../services/resolution/app/chain.py) · Kafka topic `log.correlated`.

### Chain of Responsibility

```python
def build_resolution_chain() -> ResolutionHandler:
    return RuleMatchHandler(DiagnosticEscalationHandler())
```

```mermaid
flowchart TB
  Correlated[log.correlated] --> Ctx{Fetch error_id + product<br/>case-mgmt /error-context}
  Ctx --> Rule[RuleMatchHandler]
  Rule -->|GET /playbooks/match<br/>error_code, module, sig_hash, error_id| KB[knowledge-base]
  KB --> Hit{Match?}
  Hit -->|conf ≥ 0.70| Resolved[Publish resolution.matched + POST /resolutions]
  Resolved --> Jira[connector-hub /tickets/ensure]
  Resolved --> Notify[notification SSE]
  Hit -->|no or conf < 0.70| Diag[DiagnosticEscalationHandler]
  Diag --> DiagKafka[diagnostic.requested]
```

### What happens on a hit

`handle_correlated` (resolution/worker.py:80):

1. Fetch **error context** from case-management: `GET /api/v1/cases/{case_id}/error-context` → `{error_id, product}` (Lane B link, if any).
2. Run the chain with this context. `RuleMatchHandler` calls **knowledge-base** `GET /api/v1/playbooks/match`:
   - **Lane B fast path** — if `error_id` is present, KB matches it directly against `client_error_ids[]` in the playbook (confidence 0.92).
   - **Lane A path** — match by `signature_hash` first, then `error_code + module` (confidence 0.85 or 0.75).
3. If confidence ≥ 0.70:
   - `POST /api/v1/resolutions` to case-management (case status → `resolved`).
   - `POST /api/v1/notify` to notification (SSE to the UI).
   - `POST /internal/v1/tickets/ensure` to connector-hub (Jira create/link, idempotent).
4. Else `DiagnosticEscalationHandler` publishes `DiagnosticRequestedEvent` → diagnostic-worker (multi-agent triage).

### Redis caching

`_match_playbook` caches `(error_code, module, signature_hash)` → playbook+confidence in Redis. KB changes invalidate via TTL (not active push, today).

### Why it is a chain, not an if-else

Adding a tier (e.g. **Tier 2 — kNN similarity** over closed cases) means inserting one handler between `RuleMatchHandler` and `DiagnosticEscalationHandler`. No changes to `worker.py`.

```python
def build_resolution_chain():
    return RuleMatchHandler(
        SimilarityHandler(            # ← future Tier 2
            DiagnosticEscalationHandler()))
```

---

## 5. Diagnostic service (the "smart" fallback)

**Code:** [`services/diagnostic/`](../../services/diagnostic/) · Kafka topic `diagnostic.requested` · sync API `POST /api/v1/agent/workflow`.

When resolution cannot match, an **agent pipeline** assembles a **targeted collection request**:

```mermaid
flowchart LR
  Diag[diagnostic.requested] --> T[TriageAgent]
  T -->|routes by error_code prefix| RC[RootCauseAgent]
  RC -->|LLM or template| EV[Evidence list]
  EV --> Coll[CollectionAgent]
  Coll --> Manifest[CollectionManifest]
  Manifest --> CM[POST /collection-requests<br/>case status = needs_collection]
  Manifest --> Notify[POST /notify]
```

| Agent | File | Output |
|-------|------|--------|
| Triage | `agents/triage_agent.py` | `priority`, `urgency`, `route`, attempts KB match again |
| Root cause | `agents/root_cause_agent.py` | `hypotheses[]`, **`missing_evidence[]`** (the key field) |
| Collection | `agents/collection_agent.py` | `CollectionManifest` — files, log channels, env vars, hours of context |

`RootCauseAgent` calls `DiagnosticStrategyFactory.create(settings)` which picks **template**, **Ollama**, or **Bedrock** based on `LLM_PROVIDER` env. Templates use the **knowledge-base evidence_templates.json** as a deterministic baseline so the loop always terminates with *something* useful, even when the LLM is offline.

`CollectionManifest` lands in `collection_requests` (Postgres) and Lane B's signed reverse-payload mechanism turns it into a verified manifest the desktop collector executes. See [12-client-process-model.md](./12-client-process-model.md).

---

## End-to-end timing (POC, local Docker)

| Step | Median |
|------|--------|
| Upload → S3 + Kafka publish | ~150 ms |
| parser-worker | ~80 ms / MB |
| correlation-worker (incl. OpenSearch indexing) | ~200 ms / 100 events |
| resolution-worker (KB cached) | ~30 ms |
| connector-hub → Jira REST | ~700 ms |
| **Upload to UI "resolved"** | **2–4 s** for a known issue |

For an unknown issue the diagnostic path adds 1–3 s for the LLM call (template path is essentially instant).

---

## Code paths at a glance

| Topic | Code |
|-------|------|
| Parser registry / strategy | `services/parser/app/parsers/registry.py` |
| `NormalizedEvent` model | `packages/shared-python/src/portal_shared/models.py` |
| Signature builder | `services/correlation/app/worker.py:_build_signature` |
| OpenSearch index mapping | `services/correlation/app/worker.py:_ensure_index` |
| Resolution chain | `services/resolution/app/chain.py` |
| Confidence threshold | `services/resolution/app/chain.py:CONFIDENCE_THRESHOLD = 0.70` |
| Agent pipeline | `services/diagnostic/app/agents/orchestrator.py` |
| Connector hub Jira POC | `services/connector-hub/app/adapters/jira.py` |

---

## Next

- [17-knowledge-base.md](./17-knowledge-base.md) — how KB content is authored and stays accurate
- [05-correlation.md](./05-correlation.md) — improvement roadmap (kNN, stack normalization, bursts)
- [06-resolution-and-version-policy.md](./06-resolution-and-version-policy.md) — `affected_versions`, regression detection
