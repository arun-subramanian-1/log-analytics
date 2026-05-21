# Log Analytics Portal — Architecture Index

Interview focus: **pattern identification**, **issue labeling**, **multi-format log parsing**, **full ITSM** (Jira / Salesforce), **version-aware defect tracking**, and **dual ingest** (log streaming + client-declared `error_id`).

**Service catalog (interview):** [20-textbook-narrative.md §5b](../internal-docs/20-textbook-narrative.md#5b-service-catalog--maps-to-00-index-diagram) — what each microservice does, mapped to the diagram below.

## Document map

> **Unsure what a term means?** → [../glossary.md](../glossary.md) — domain concepts, services, infra (KEDA, MSK, EVTX, …), patterns, security.

| Doc | Topic |
|-----|--------|
| [01-conceptual-model.md](./01-conceptual-model.md) | Entities, glossary, ER diagrams |
| [02-client-context-and-ingestion.md](./02-client-context-and-ingestion.md) | `ClientContext` envelope, Lane A/B ingest, API sketch |
| [03-storage-and-retention.md](./03-storage-and-retention.md) | S3, MSK, OpenSearch, Aurora, Redis — where logs live |
| [04-parsing.md](./04-parsing.md) | Raw / Windows EVTX / macOS unified → `NormalizedEvent` |
| [05-correlation.md](./05-correlation.md) | Signatures, labeling, correlation improvements |
| [06-resolution-and-version-policy.md](./06-resolution-and-version-policy.md) | Playbooks, tiers, 1.4 vs 1.5 policy, occurrence FSM |
| [07-itsm-connectors.md](./07-itsm-connectors.md) | Full Jira + Salesforce bidirectional integration; **§ Repository POC** = canonical ITSM + customer-notification truth |
| [08-sentry-like-extension.md](./08-sentry-like-extension.md) | Lane B: client-declared `error_id` + supporting logs |
| [09-use-cases.md](./09-use-cases.md) | End-to-end flows (UC-1 through UC-7) |
| [10-observability-and-metrics.md](./10-observability-and-metrics.md) | Metrics, Excalidraw guide, repo mapping |
| [11-opentelemetry.md](./11-opentelemetry.md) | OTel OTLP, FastAPI/httpx instrumentation |
| [12-client-process-model.md](./12-client-process-model.md) | Launcher + standalone collector, trigger file, capture |
| [13-throttling-and-server-case-id.md](./13-throttling-and-server-case-id.md) | Server case_id, throttle rules |
| [14-regression-and-source-tracking.md](./14-regression-and-source-tracking.md) | Source URL, regression tickets (future) |
| [15-case-id-vs-itsm-ids.md](./15-case-id-vs-itsm-ids.md) | Portal case_id vs Jira/SF — client never sends case_id |
| [16-pipeline-internals.md](./16-pipeline-internals.md) | **Parser / NormalizedEvent / correlation / signature / resolution — how each is built** |
| [17-knowledge-base.md](./17-knowledge-base.md) | **How the KB is built and stays accurate** (playbooks, evidence templates, source maps) |
| [internal-docs/20-textbook-narrative.md §5b](../internal-docs/20-textbook-narrative.md#5b-service-catalog--maps-to-00-index-diagram) | **Interview service catalog** — every box in the diagram + deployable services |
| [../interview-answer.md](../interview-answer.md) | **Interview-question answer** — automated troubleshooting + smart diagnostic |
| [internal-docs/00-index.md](../internal-docs/00-index.md) | **Design patterns catalog** (BFF, Strategy, Saga, etc.) |

---

## High-level architecture

```mermaid
flowchart TB
  subgraph ingest [Ingestion]
    LaneA[Lane A log streaming]
    LaneB[Lane B client error_id]
    IngestSvc[IngestionService]
    S3[(S3 Raw Logs)]
    Kafka[(MSK / Kafka)]
    CaseMgmt[CaseManagement<br/>error_id to case_id]
  end

  subgraph parse [Parse and Normalize - Lane A attachments]
    Parser[ParserWorkers]
    Canon[NormalizedEvent Stream]
  end

  subgraph correlate [Correlation - Lane A bucket]
    CorrWorker[CorrelationService]
    OS[(OpenSearch Timeline)]
    SigEngine[SignatureBuilder]
  end

  subgraph resolve [Resolution - both lanes converge]
    ResWorker[ResolutionService]
    KB[(Knowledge Base)]
    VersionGate[Version Policy Engine]
  end

  subgraph itsm [ITSM]
    ConnHub[Connector Hub]
    Jira[Jira]
    SF[Salesforce]
  end

  LaneA --> IngestSvc
  LaneB --> IngestSvc
  IngestSvc --> S3
  IngestSvc --> Kafka
  IngestSvc --> CaseMgmt
  Kafka --> Parser
  Parser --> Canon
  Canon --> CorrWorker
  CorrWorker --> OS
  CorrWorker --> SigEngine
  SigEngine --> Kafka
  Kafka --> ResWorker
  CaseMgmt -.->|error_id on case| ResWorker
  ResWorker --> VersionGate
  ResWorker --> KB
  ResWorker --> ConnHub
  ConnHub --> Jira
  ConnHub --> SF
```

**Lane A vs Lane B on this diagram:** Lane A derives a **signature** in correlation (`SignatureBuilder` → `log.correlated`). Lane B does **not** go through the labeler/signature path — ingestion assigns a **case bucket** from client `error_id` (`CaseManagement`), and resolution loads that `error_id` from the case when matching KB playbooks (`client_error_ids[]`). Both lanes meet at **Resolution + KB**, not at correlation. See [05-correlation.md](./05-correlation.md) (Lane B direct map) and [16-pipeline-internals.md](./16-pipeline-internals.md) (resolution fetches `/error-context`).

---

## Dual ingest summary

| Lane | Bucket ID source | Typical client |
|------|------------------|----------------|
| **A — Log streaming** | Derived from logs (`FailureSignature` hash) | Agent, support upload |
| **B — Client error report** | Client sends `error_id` + supporting logs | Desktop/service SDK |

Both lanes share **ClientContext** (product, version, date, sku, license_id, …) and converge on one **Issue catalog** via **KB + resolution** — not via one shared “issue labeler” box. Lane A buckets by **signature** (correlation); Lane B buckets by **`error_id`** (case-management at ingest). See [02-client-context-and-ingestion.md](./02-client-context-and-ingestion.md) and [08-sentry-like-extension.md](./08-sentry-like-extension.md).

---

## Interview talking points

1. **One canonical event model** — correlation is OS-agnostic; parsers are the only OS-specific layer.
2. **Issues ≠ signatures ≠ error_id** — signatures are server-detected (Lane A); `error_id` is client-declared (Lane B); Issues are curator-owned KB records. Lane B does not pass through correlation’s signature labeler.
3. **Version policy prevents false calm** — fix in 1.5 does not auto-ignore 1.5 logs; distinguish pending deploy vs regression.
4. **ITSM is bidirectional and idempotent** — portal owns issue truth; Jira/SF own assignee/SLA; webhooks sync back.
5. **Dual ingest is the differentiator** — log-only customers and SDK-instrumented apps share one portal and one Jira ticket.

---

## Repository mapping (quick)

> **Interview:** full service-by-service table (ports, Kafka, Lane A/B, POC gaps) → [20-textbook-narrative.md §5b](../internal-docs/20-textbook-narrative.md#5b-service-catalog--maps-to-00-index-diagram). Stage internals → [16-pipeline-internals.md](./16-pipeline-internals.md).

| Design component | Code path |
|------------------|-----------|
| Raw / Windows / macOS parsers | `services/parser/app/parsers/` |
| Signature build | `services/correlation/app/worker.py` |
| Rule resolution | `services/resolution/` + `services/knowledge-base/` |
| Product lib (`log_collector_lib`) | `clients/cpp/log-collector-lib/` |
| Collector process | `clients/cpp/log-collector/` (`src/internal/`) |
| Lane B ingest + throttle | `services/ingestion/app/main.py`, `throttling.py` |
| Server case_id mapping | `services/case-management/` (`error_case_mappings`) |
| Reverse-payload manifests | `services/ingestion/app/reverse_payload_*.py` |
| ITSM Jira (POC, no webhooks) | **Done** `services/connector-hub/` · full bidirectional: doc 07 |
| BFF + analyst UI | `apps/bff/`, `apps/web/` |
| SSE notifications | `services/notification/` |
| Diagnostic agents | `services/diagnostic/` (API + worker) |

See [10-observability-and-metrics.md](./10-observability-and-metrics.md) for full table.
