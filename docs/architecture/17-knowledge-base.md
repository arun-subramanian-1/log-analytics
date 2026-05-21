# Knowledge Base — how it is built and maintained

[← Index](./00-index.md)

The KB is the **brain** of the portal. Everything the system "knows" about a problem and its fix lives here. This doc describes content shape, sources, the curator workflow, and the feedback loop that keeps it accurate.

---

## What the KB actually serves

The `knowledge-base` service (`services/knowledge-base/`) exposes four endpoints; everything else in the portal is a consumer.

| Endpoint | Used by | Returns |
|----------|---------|---------|
| `GET /api/v1/playbooks/match?error_code&module&signature_hash&error_id` | resolution-worker, diagnostic triage agent | Best-match `Playbook` or `null` |
| `GET /api/v1/playbooks` | KB admin UI (`apps/web/Playbooks` page) | All playbooks |
| `POST /api/v1/playbooks` | KB admin UI | Upsert a playbook |
| `GET /api/v1/evidence-templates?error_code` | diagnostic root-cause agent | Which files / logs / env vars to ask the device for |
| `GET /api/v1/source-maps/resolve?error_code&module` | correlation-worker | Enrich `NormalizedEvent` with source file + line |

The contract is a Pydantic model — `Playbook` (`packages/shared-python/src/portal_shared/models.py`) — so any storage backend can be swapped behind `PlaybookStorePort`.

---

## Storage model

### Playbook entity

```python
class Playbook(BaseModel):
    playbook_id: str               # pb-auth-timeout
    title: str                     # customer-facing
    root_cause: str                # one paragraph for the case detail UI
    steps: list[PlaybookStep]      # ordered, customer-runnable
    signature_hash: Optional[str]  # Lane A direct match
    error_codes: list[str]         # Lane A heuristic match
    client_error_ids: list[str]    # Lane B exact match  ← added in this PR
    modules: list[str]             # narrow Lane A match
    estimated_minutes: int
    tags: list[str]
    affected_versions: list[str]   # derived (see below)
    fixed_in_version: Optional[str]
    suspected_introduced_in_version: Optional[str]  # never drives policy
```

### Why three different match keys

The KB has to answer **two completely different questions**:

| Question | Comes from | Match key |
|----------|------------|-----------|
| "The client told us exactly what broke" | Lane B SDK `error_id` | `client_error_ids` |
| "We had to guess from logs" | Lane A correlation `FailureSignature` | `signature_hash`, then `error_code + module` |

One playbook may answer both — `pb-db-connection` matches `error_id="DB_CONN.REFUSED.V1"` **and** `error_code="DB_CONN_REFUSED"`. Curators do not have to duplicate steps.

### Today's storage

JSON files in [`services/knowledge-base/app/data/`](../../services/knowledge-base/app/data/) loaded at startup:

- `playbooks.json`
- `evidence_templates.json`
- (`source_maps.json` is in-memory in `main.py` for the POC; trivially file-backed)

This is the **read-only** path. The `POST /playbooks` endpoint appends in memory; persistence to the JSON file is a follow-up.

### Tomorrow's storage

```mermaid
flowchart LR
  KBSvc[knowledge-base service] -->|PlaybookStorePort| Adapter
  Adapter -->|today| JSON[(JSON files)]
  Adapter -->|next| Postgres[(playbooks, signature_issue_map,<br/>error_id_issue_map)]
  Adapter -->|search| OS[(OpenSearch knn message_embedding)]
```

`PlaybookStorePort` (`packages/shared-python/src/portal_shared/ports.py`) is already in place — swapping in a Postgres adapter does not touch correlation/resolution.

---

## How a playbook gets into the KB (5 sources)

```mermaid
flowchart TB
  subgraph Sources
    Eng[Engineering: fix PR landed] -->|JSON entry| PR[PR to playbooks.json]
    Support[Support: solved ticket] -->|Curator UI| API[POST /api/v1/playbooks]
    Mining[Cluster mining: candidate_issue] -->|Curator approves| API
    Vendor[Vendor / OS KB import] -->|ETL job| PR
    Doc[Existing runbooks] -->|Markdown -> Playbook converter| PR
  end
  PR --> Review[Code review + CODEOWNERS]
  Review --> Merge[Merge to main]
  Merge --> Deploy[Image rebuild → knowledge-base pod]
  API --> Live[Live in-memory + audit log]
```

| Source | When | Who | Path into KB |
|--------|------|-----|--------------|
| **Engineering** | Fix PR is merged | Dev | Add `Playbook` JSON in the same PR — code review covers correctness. `fixed_in_version` set to the next release tag |
| **Support engineer** | Ticket closed as resolved | Support | Curator UI (`apps/web/PlaybooksPage`) → `POST /playbooks`. Captures the steps that actually worked |
| **Cluster mining** | Correlation creates a `candidate_issue` (unknown bucket with N occurrences) | Curator approves | UI promotes it; signature → `signature_hash`, mined message fragments → `message_pattern` |
| **Vendor / OS KB** | EVTX event IDs, well-known OS errors | One-off ETL | Bulk JSON import (e.g. all Windows `Service Control Manager` `EventID=7034` errors → reboot playbook) |
| **Existing customer runbooks** | Onboarding | Curator | Markdown → `PlaybookStep[]` via a small converter |

### Playbook lifecycle

```mermaid
stateDiagram-v2
  [*] --> draft
  draft --> review : curator submits
  review --> live : approved + tests pass
  live --> deprecated : fixed_in_version shipped + rate drops
  live --> review : edit / feedback says wrong
  deprecated --> archived : 90 d no occurrences
  archived --> [*]
```

---

## How the KB stays **accurate** (feedback loop)

A playbook that worked yesterday can be wrong tomorrow (new release, customer environment change). Three mechanisms keep content honest:

### 1. Outcome telemetry from resolutions

`resolution-worker` writes a row in `resolutions` whenever it matches. The case-detail UI lets the analyst mark **"did this fix it?"**:

```mermaid
flowchart LR
  Case[Case detail] -->|Mark resolved/not| API[PATCH /resolutions/{id}/outcome]
  API --> DB[resolutions.outcome]
  DB --> Job[Nightly precision job]
  Job --> Metric[kb.playbook.precision per playbook_id]
  Metric --> Alert{precision < 0.6?}
  Alert -->|yes| Demote[Open KB issue<br/>auto-demote to draft]
```

A playbook with precision < 0.6 over its last 50 applications is auto-demoted to `draft` and pinged on Slack.

### 2. `affected_versions` drift detection

Whenever an Issue accumulates a new `observed_version` past its `fixed_in_version`, the **regression detector** kicks in (see [14-regression-and-source-tracking.md](./14-regression-and-source-tracking.md)). The playbook stays live but a fresh Jira ticket is created — the KB never silently swallows regressions.

### 3. Curator audit trail

Every `POST /playbooks` is wrapped by case-management's audit log (`audit_logs` table: `actor`, `action`, `target`, `at`, `diff`). KB changes are reviewable and revertible.

---

## Evidence templates — the **other** KB content

When a log indicates an **unknown** failure, the diagnostic root-cause agent calls `GET /api/v1/evidence-templates?error_code=...`. The KB returns a deterministic list of "what to ask the device for":

```json
{
  "family": "auth",
  "error_codes": ["AUTH_TIMEOUT"],
  "items": [
    {"type": "file", "path_glob": "%ProgramData%/MyApp/config.xml",
     "reason": "Contains auth endpoint and timeout settings", "priority": 1},
    {"type": "log",  "channel": "Application", "provider": "MyApp.Auth",
     "hours": 24, "reason": "Extended auth trace logs", "priority": 2}
  ]
}
```

This is the contract that powers **smart, targeted collection** instead of "give us everything". The diagnostic agent enriches the template list with LLM-proposed extras (config keys, OS commands) before producing the signed `CollectionManifest` (see [16-pipeline-internals.md](./16-pipeline-internals.md#5-diagnostic-service-the-smart-fallback)).

Evidence templates are authored the same way as playbooks; the curator UI has a "templates" tab.

---

## Source maps

Tiny but critical: `error_code:module → source_file:line`. Three sources:

| Method | When |
|--------|------|
| Manual | A handful of well-known errors, hand-curated for the demo |
| Build-time | CI uploads PDB/dSYM/JS map to `s3://portal-source-maps/{product}/{build_hash}/` and registers the mapping with KB |
| Stack walk | Parser extracts `at File.cls(File:line)` → KB writes the row on first sight |

`resolve_source_url` in `ingestion/app/throttling.py` looks up a per-(tenant, product) template from `services/ingestion/config/source_url_templates.yaml` and combines it with `client_context.commit_sha` (the caller binary's SHA) + the callsite to render `https://github.com/.../blob/{sha}/{file}#L{line}` — surfaced as `source_url` on every error response. The client never carries the template.

---

## The match algorithm (Lane A + B)

`JsonPlaybookStore.match_playbook` (`services/knowledge-base/app/adapters/json_playbook_store.py`):

```python
def match_playbook(self, *, error_code, module, signature_hash, error_id):
    # 1. Strongest: exact signature_hash match (Lane A — curator-linked sig)
    for pb in self._playbooks:
        if signature_hash and signature_hash == pb.get("signature_hash"):
            return Playbook(**pb)
    # 2. Lane B: client-declared error_id matches client_error_ids[]
    for pb in self._playbooks:
        if error_id and error_id in pb.get("client_error_ids", []):
            return Playbook(**pb)
    # 3. Lane A heuristic: error_code (+ optional module narrowing)
    for pb in self._playbooks:
        if error_code and error_code in pb.get("error_codes", []):
            if not module or module in pb.get("modules", []) or not pb.get("modules"):
                return Playbook(**pb)
    return None
```

Order matters: a **curator-linked signature** beats a **client-declared error_id** which beats a **string heuristic**. This keeps the highest-trust evidence on top.

Confidence is **not** computed in the KB — it is the resolution worker's call based on which key matched (`chain.py`):

| Match key | Confidence |
|-----------|-----------|
| `error_id` (Lane B) | 0.92 |
| `signature_hash` + `error_code` | 0.92 |
| `error_code` only | 0.85 |
| heuristic regex on message | 0.60 |

Anything below `CONFIDENCE_THRESHOLD = 0.70` falls into the diagnostic path.

---

## Roadmap

| Item | Why |
|------|-----|
| Postgres-backed `PlaybookStorePort` adapter | Real multi-tenant editing, audit, partial updates |
| Embedding column on `Playbook.message_pattern` | kNN tier-2 match for novel signatures |
| Curator UI for `affected_versions` and `fixed_in_version` | Make version-policy edits first-class |
| Playbook DSL (YAML w/ JSONLogic / CEL) | Conditional steps: "if `os=windows`, also …" |
| Cross-tenant KB sharing (opt-in, hash-only) | Industry-wide early warning |

---

## Where to look in code

| Concern | Path |
|---------|------|
| Adapter port | `packages/shared-python/src/portal_shared/ports.py` (`PlaybookStorePort`) |
| JSON adapter | `services/knowledge-base/app/adapters/json_playbook_store.py` |
| Match endpoint | `services/knowledge-base/app/main.py:match_playbook` |
| Seed data | `services/knowledge-base/app/data/{playbooks,evidence_templates}.json` |
| Resolution consumer | `services/resolution/app/chain.py:RuleMatchHandler` |
| KB admin UI | `apps/web/src/pages/PlaybooksPage.tsx` |

---

## Next

- [16-pipeline-internals.md](./16-pipeline-internals.md) — how matches are produced
- [06-resolution-and-version-policy.md](./06-resolution-and-version-policy.md) — `affected_versions`, regression
- [interview-answer.md](../interview-answer.md) — KB role in the automated-troubleshooting story
