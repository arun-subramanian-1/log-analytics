# Glossary

Single reference for every acronym, tool, and domain concept in this repo. Skim it before reading architecture docs or interview prep. Terms are grouped by topic and alphabetised within each group.

> Convention: **bold** = the term, *italic* = a related term defined elsewhere in this glossary.

---

## Portal domain concepts

**affected_versions** — List of all `client_context.version` values where an *Issue* has been observed. **Derived** by set-union over occurrences (never hand-edited). Replaces the older `introduced_in_version` because we rarely know the introducing build with certainty; we only know what we have observed. See [01-conceptual-model.md](architecture/01-conceptual-model.md).

**case_id** — Server-assigned UUID for one customer-visible support case in the portal. Different from Jira issue key and Salesforce case ID — those live in the *connector-hub*. Clients never send `case_id`; the server assigns it via `find-or-create-for-error`. See [15-case-id-vs-itsm-ids.md](architecture/15-case-id-vs-itsm-ids.md).

**ClientContext** — Metadata block that accompanies every ingest (Lane A or Lane B): `tenant_id`, `product`, `version`, `os`, `sku`, `license_id`, `build_hash`, etc. Drives version policy, ITSM routing, and SKU-scoped suppression. See [02-client-context-and-ingestion.md](architecture/02-client-context-and-ingestion.md).

**CollectionManifest** — Structured, *Ed25519*-signed payload that tells the desktop collector exactly which files / log channels / env vars to gather and why. Produced by the *diagnostic* agents when *resolution* cannot match a known *Issue*. Replaces the traditional "send us everything" support request.

**confidence** — Score (0.0–1.0) attached to a resolution match. `0.92` for an `error_id` or curator-linked `signature_hash` match, `0.85` for `error_code` only, `0.60` for heuristic-only. The 0.70 threshold (`CONFIDENCE_THRESHOLD` in `services/resolution/app/chain.py`) gates whether resolution acts or escalates to *diagnostic*.

**error_id** — Client-declared symbolic name of an error, e.g. `AUTH_TIMEOUT.LOGIN.V1`. Owned by application source, versioned with a `.V1`/`.V2` suffix so the meaning is stable across builds. Authoritative bucket key for *Lane B*. See [08-sentry-like-extension.md](architecture/08-sentry-like-extension.md).

**error_instance_id** — Client-generated UUID for *one* occurrence of an `error_id` on a device. Used for idempotency and timeline ordering. Carries no security meaning.

**event_id** — UUID for a single *NormalizedEvent*. Used as the OpenSearch `_id` so re-indexing is idempotent (today: a `uuid4()`; deterministic hash on the roadmap).

**FailureSignature** — Server-derived fingerprint of an error: `sha256(error_code:module:message[:200])[:16]`. Bucket key for *Lane A*. Stable across builds of the same product; collides only on genuinely similar errors. See [05-correlation.md](architecture/05-correlation.md).

**fixed_in_version** — First product release containing the fix for an *Issue*. Manually set by a KB curator. Drives the version-policy decision matrix (actionable / pending upgrade / regression).

**idempotency_key** — Client-supplied unique key on `POST /api/v1/errors` so retries of the same logical event do not create multiple cases. Stored in Redis with a short TTL.

**install_id** — Per-installation stable UUID written by the installer. Used for cohorting across upgrades on the same deployment.

**device_id** — Installer-generated UUID in `portal-collector-profile.json`. The collector reads it into `ClientContext.device_id` on every request — no bootstrap round-trip to mint a server-side ID. Used for fleet joins, throttle scoping, and cross-lane case timeline. Distinct from per-product identity (each product binary may carry its own `device_id` on the same machine).

**Issue** — Curated KB record that unifies one underlying problem across all the signals that point to it: signatures, error_ids, playbooks, ITSM tickets. The unit of knowledge. Example: `ISSUE-1042 — AUTH_TIMEOUT during token refresh`.

**Lane A / Lane B** — Two ingest paths. **Lane A** is *log streaming* — the client (or support engineer) uploads log files; the server derives a *FailureSignature*. **Lane B** is *client error report* — the SDK declares an *error_id* and supporting context; triggers include caught exceptions, periodic health checks, and the **`user.reported.*`** namespace when the user clicks "Report a problem" with no exception. Both converge on the same *Issue* catalogue. See [02-client-context-and-ingestion.md](architecture/02-client-context-and-ingestion.md) and [08-sentry-like-extension.md](architecture/08-sentry-like-extension.md).

**LogBatch** — One uploaded archive of logs (Lane A). Has a `batch_id`, `s3_uri`, list of *LogType*s, and a parsed-status. Stored in Postgres `log_batches`; raw bytes in S3.

**LogType** — Enum: `raw_text` | `windows_event` | `macos_unified`. Selects the parser strategy. See [04-parsing.md](architecture/04-parsing.md).

**NormalizedEvent** — The canonical Pydantic record produced by any parser. Same schema regardless of input format. Correlation, KB, OpenSearch, and the UI only ever see this — they never branch on OS. Fields: `event_id`, `batch_id`, `case_id`, `tenant_id`, `timestamp`, `level`, `component`, `message`, `error_code`, `module`, `source_file`, `source_line`, `structured_fields`, `raw_pointer`.

**Occurrence** — One detection of an *Issue* on one *case* at one point in time. Carries `observed_version`, status (`detected`, `actionable`, `suppressed`, `regression`), and links back to the source evidence.

**Playbook** — Customer-runnable fix steps attached to an *Issue*. Has `title`, `root_cause`, ordered `steps[]`, `estimated_minutes`, plus match keys (`signature_hash`, `error_codes[]`, `client_error_ids[]`, `modules[]`). Source data: `services/knowledge-base/app/data/playbooks.json`.

**portal-collector-profile.json** — Install-time JSON that bakes in `tenant_id`, `ingestion_url`, the embedded Ed25519 public key, and rotation metadata. Loaded **only** by the standalone *log-collector* process — never by product apps.

**reverse_payload** — A signed *CollectionManifest* delivered to the desktop collector. The endpoint fetches it from `GET /api/v1/reverse-payload-manifests/{id}`, verifies the *Ed25519* signature, and runs only allowlisted commands. See [12-client-process-model.md](architecture/12-client-process-model.md).

**signature_hash** — 16-character hex string; the bucket key for *Lane A*. See *FailureSignature*.

**SKU scope** — A KB-level field that restricts an *Issue* / *Playbook* to specific product editions (e.g. `["enterprise"]`). Occurrences from out-of-scope SKUs are counted but suppressed in the customer UI.

**source_url** — Deep link to the source line that produced an error. Computed server-side by `resolve_source_url` (in `services/ingestion/app/throttling.py`) from `client_context.commit_sha` (the **calling product binary's** SHA, threaded through the trigger file), `callsite.file`, `callsite.line`, and a **server-side** template loaded from `services/ingestion/config/source_url_templates.yaml`, matched on `(tenant_id, product)`. The URL template is never shipped to clients — git-host migrations must not require redeploying desktop binaries. Renders e.g. `https://github.com/.../blob/{sha}/{file}#L{line}`.

**throttling** — Server-side rate limit per `(tenant, error_bucket)` consulted on every `POST /api/v1/errors`. Returns `collect` or `count_only`. When `count_only`, ingestion just increments a counter — no log capture, no Kafka publish. See [13-throttling-and-server-case-id.md](architecture/13-throttling-and-server-case-id.md).

---

## Services in this repository

**auth-adapter** — Sidecar that translates tenant-specific identity (OIDC, SAML, mTLS cert) into a portal-internal session token. Keeps tenant identity quirks out of the rest of the codebase.

**BFF** (Backend-for-Frontend) — `apps/bff`. FastAPI service that aggregates calls to multiple microservices for the web UI, returning a single `CaseDetail` (etc.) so the React app stays thin. Pattern: *Facade* + API Gateway.

**case-management** — Owns the Postgres tables for cases, error mappings, devices, external tickets, audit logs, resolutions. Source of truth for `case_id`.

**connector-hub** — The only service that talks to *Jira* (and, in the future, Salesforce). All ITSM access goes through `POST /internal/v1/tickets/ensure`. Pattern: *Adapter* / Anti-Corruption Layer.

**correlation-worker** — Kafka consumer (`log.batch.parsed`). Enriches events via source maps, indexes them in OpenSearch, builds a *FailureSignature*, publishes `log.correlated`. See [16-pipeline-internals.md](architecture/16-pipeline-internals.md).

**diagnostic** — FastAPI service + Kafka worker that runs the multi-agent pipeline (Triage → RootCause → Collection) to produce a *CollectionManifest* when *resolution* cannot match an *Issue*.

**ingestion** — Edge API. Accepts `POST /api/v1/errors` (Lane B), `POST /api/v1/batches/upload` (Lane A), `POST /api/v1/agent/heartbeat`. Writes raw bytes to S3, publishes Kafka events, calls *throttling*, *case-management*, *connector-hub* synchronously.

**knowledge-base** — Read-mostly service exposing *Playbooks*, *evidence templates*, and *source maps*. Backed by JSON in the POC; *PlaybookStorePort* lets us swap in Postgres later.

**log-collector** — Standalone C++ binary at `clients/cpp/log-collector/`. Spawned by *log_collector_lib*. Loads `portal-collector-profile.json`, captures OS logs, uploads via Lane A or Lane B, verifies *reverse payload* signatures.

**log_collector_lib** — Tiny C++ library at `clients/cpp/log-collector-lib/`. Linked by product apps. Provides `REPORT_ERROR` / `LOG_INFO` macros and spawns *log-collector* via fork+exec. Contains **no HTTP, no profile parsing, no signing keys** — those are all in the spawned process.

**notification** — Server-Sent-Events broker. Pushes case-detail updates ("resolution matched", "diagnostic completed") to the web UI in near real time.

**parser-worker** — Kafka consumer (`log.batch.received`). Downloads the S3 object, runs the right *parser strategy* from the registry, publishes `LogBatchParsedEvent`.

**portal-agent** — Rust binary at `agents/core/`. Endpoint-side agent that registers the device, uploads support archives (Lane A), polls for commands, sends heartbeats. Replaces shipping C++ everywhere it would otherwise be needed (the C++ surface is only the product apps + collector).

**resolution-worker** — Kafka consumer (`log.correlated`). Runs the *Chain of Responsibility* (`RuleMatchHandler` → `DiagnosticEscalationHandler`), writes resolutions, notifies UI, ensures Jira ticket.

---

## Infrastructure & platform

**Adminer** — Lightweight web UI for inspecting Postgres. Runs in the Docker Compose stack at `http://localhost:8080`. Convenient for the demo; not a production tool.

**Alembic** — Python schema migration tool used by *case-management* (Postgres). `compose-up.sh` runs `command.upgrade(cfg, 'head')` before app services start.

**AWS Secrets Manager** — Production secrets store (Jira API token, KMS-encrypted DB passwords, etc.). In dev, replaced by LocalStack's Secrets Manager emulator.

**Bedrock** — Amazon's managed LLM platform. Optional adapter (`services/diagnostic/app/bedrock_client.py`) used by the root-cause agent when `LLM_PROVIDER=bedrock`. Falls back to *Ollama* or a deterministic template strategy otherwise.

**EKS** (Elastic Kubernetes Service) — AWS managed Kubernetes. Production deployment target. Helm charts in `infra/helm/`.

**external-secrets** — Kubernetes operator that syncs *AWS Secrets Manager* values into in-cluster `Secret` resources. Configured via `external-secrets.enabled: true` in the Helm values.

**Glacier** — S3's cold-storage tier. Raw log objects move there after 90 days hot retention.

**Helm** — Kubernetes package manager. Charts at `infra/helm/portal/` (umbrella) and `infra/helm/portal-service/` (per-service template).

**KEDA** (Kubernetes Event-Driven Autoscaling) — Operator that scales Kubernetes Deployments based on **external metrics** (not just CPU/memory). In this repo, KEDA watches **Kafka consumer-group lag** for each worker; when *parser-worker*'s lag on `log.batch.received` exceeds `lagThreshold` (100 messages by default), KEDA adds replicas up to `maxReplicas`. Same pattern for correlation-worker, resolution-worker, diagnostic-worker. Defined per service in `infra/helm/portal-service/templates/keda-scaledobject.yaml`. The reason this matters: Kafka workers are *not* CPU-bound in steady state, so the standard Horizontal Pod Autoscaler (HPA) cannot tell when they are falling behind. KEDA bridges the gap.

**Kafka** — Distributed log used as the event bus between services. Topics: `log.batch.received`, `log.batch.parsed`, `log.correlated`, `failure.signature.detected`, `resolution.matched`, `diagnostic.requested`, `client.error.received`, `client.error.counted`, `agent.workflow.completed`. Key = tenant (or case) for ordered partitioning.

**KMS** (Key Management Service) — AWS-managed cryptographic keys. Used to encrypt S3 buckets and DB at rest, with per-tenant CMKs in the production target.

**LocalStack** — Local emulator for AWS services. Runs in Docker Compose (`http://localhost:4566`) and provides S3 + Secrets Manager for development. Same code path as real AWS — the only difference is `AWS_ENDPOINT_URL`.

**MSK** (Managed Streaming for Kafka) — AWS's managed Kafka. Production target; local dev uses vanilla Confluent Kafka in Docker.

**Ollama** — Local LLM runtime (`http://localhost:11434`). Used by the diagnostic root-cause agent when `LLM_PROVIDER=ollama`. Lets us develop the agent path without paying for cloud LLM calls.

**OpenSearch** — Apache-licensed fork of Elasticsearch. Stores *NormalizedEvent*s in per-tenant indices (`events-<tenant>`) for the analyst timeline UI and future kNN match. Vector kNN is a built-in datatype (`knn_vector`). Local dev: `http://localhost:9200`.

**OpenSearch Dashboards** — Web UI for OpenSearch (the OpenSearch fork of Kibana). Runs in Docker Compose at `http://localhost:5601`. Use the "Discover" tab on the `events-*` index pattern.

**Postgres** — Primary transactional database. Owned by *case-management*. Tables include `cases`, `error_case_mappings`, `external_tickets`, `devices`, `audit_logs`, `resolutions`, `log_batches`, `collection_requests`.

**Redis** — Cache + idempotency store. Used by ingestion (`idempotency_key`) and resolution (cached playbook matches).

**s3manager** — Web UI for browsing S3 buckets, runs in Docker Compose at `http://localhost:8334`. Points at LocalStack. Image: `cloudlena/s3manager`.

**Secrets Manager** — See *AWS Secrets Manager*. Locally, LocalStack provides the same API on port 4566.

**Terraform** — Infrastructure as code for the AWS production target (VPC, EKS, MSK, S3, KMS, Secrets Manager). Lives in `infra/terraform/`.

---

## Design patterns used in this repo

**Adapter / Port** (Hexagonal Architecture) — A *Port* is an interface; an *Adapter* implements it. Used heavily — `PlaybookStorePort` (knowledge-base), `JiraAdapter` (connector-hub). Lets us swap storage / external systems without touching domain code. See [internal-docs/08-adapter-ports-hexagonal.md](internal-docs/08-adapter-ports-hexagonal.md).

**BFF** (Backend-for-Frontend) — A backend service whose sole job is to shape data for one specific frontend. We have one for the web UI (`apps/bff`). Keeps tenant-aware UI joins out of the microservices.

**Chain of Responsibility** — A handler chain where each handler either processes the request and returns, or passes it to the next. Used in `services/resolution/app/chain.py` (`RuleMatchHandler` → `DiagnosticEscalationHandler`). Lets us add tiers (kNN, burst detection) without rewriting the worker.

**CQRS** (Command Query Responsibility Segregation) — Separating writes (commands) from reads (queries) at the API or storage layer. Pragmatic version here: case-management owns writes; OpenSearch serves analyst reads. See [internal-docs/04-cqrs-read-write-split.md](internal-docs/04-cqrs-read-write-split.md).

**Factory Method** — Object creation through a method rather than `new`. `DiagnosticStrategyFactory.create(settings)` picks the LLM provider (template / Ollama / Bedrock) at runtime.

**Facade** — One object presents a unified interface to a complex subsystem. The BFF `Facade` is the canonical example here.

**Observer / SSE** — Push notifications via Server-Sent Events. `services/notification/` publishes case-update events the web UI subscribes to via `EventSource`.

**Repository / Unit of Work** — Object that mediates between domain code and persistence (`services/case-management/app/repositories/`). Hides the SQLAlchemy session so domain logic stays storage-agnostic.

**Saga / Process Manager** — Long-running, multi-step workflow with compensation. The Lane B flow is a small saga (ingest → throttle → case create → Jira ensure → response). See [internal-docs/12-saga-process-manager.md](internal-docs/12-saga-process-manager.md).

**Strategy + Registry** — Algorithms (parsers, LLM clients) registered by key and selected at runtime. `services/parser/app/parsers/registry.py` is the textbook example.

**Template Method** — Base class defines the skeleton, subclasses fill in the steps. Used in agent base class (`portal_shared.agents.base.BaseAgent`).

---

## AI / agents

**Agent (Triage / RootCause / Collection)** — One step in the diagnostic multi-agent pipeline. Each implements `BaseAgent.run(ctx)` and reads/writes the shared `AgentContext`. Composed by `DiagnosticAgentOrchestrator`.

**Analyst Copilot** — Natural-language Q&A endpoint (`POST /api/v1/agent/ask`) backed by an LLM with access to case data and KB tools. Used by support engineers, not customers.

**Bedrock** — see *Infrastructure*.

**Embedding** — A dense vector representation of text (typically 768-d from a sentence-transformer model). Planned for kNN-based similarity match over closed cases.

**Hypothesis** — Output of the root-cause agent: a candidate explanation for the failure, with a confidence score.

**kNN** (k-Nearest Neighbours) — Vector search: "find the k indexed vectors closest to this query vector". OpenSearch's `knn_vector` field type supports it natively.

**LLM** (Large Language Model) — Generic term for a model like Claude, GPT, Llama, Mistral. We use one for the root-cause agent only; everything else is rule-based.

**Ollama** — see *Infrastructure*.

**Strategy (LLM)** — `services/diagnostic/app/strategies.py`. Selects between `BedrockStrategy`, `OllamaStrategy`, and `TemplateStrategy` at runtime based on settings. Template is the deterministic fallback when no LLM is available.

---

## Security & protocol

**Allowlist** (collector) — Hard-coded list of safe commands the collector will execute even from a signed manifest. Closed set; new entries require a binary update and security review.

**Ed25519** — Public-key signature scheme. Fast, small keys (32 bytes), constant-time verification. Used to sign *reverse payloads* / *CollectionManifest*s. The collector binary embeds the public key; the portal holds the private key in *KMS*.

**Idempotency key** — Client-supplied unique token on a request so retries do not double-execute. Stored briefly in Redis. Required on `POST /api/v1/errors`.

**JWT** (JSON Web Token) — Signed token format for authentication. Used between the BFF and microservices.

**mTLS** (mutual TLS) — Both client and server present certificates. Optional between enterprise endpoints and the ingestion API.

**OAuth 3LO** (3-Legged OAuth) — The full OAuth flow with user authorisation. Production Jira integration target. POC uses Jira API tokens instead — see [PLAN.md §3](../PLAN.md#3-itsm--jira-poc).

**OIDC** (OpenID Connect) — Identity layer on top of OAuth 2. Used by the *auth-adapter* for tenant SSO.

**RLS** (Row-Level Security) — Postgres feature: rows have a policy that filters them per session. Used to enforce tenant isolation without per-tenant tables.

**SAML** — Older enterprise SSO protocol. Supported via the *auth-adapter* for customers stuck on it.

---

## Log formats & related

**dSYM** — Apple's debug-symbol bundle (`*.dSYM`). Required to symbolicate native macOS stack traces. Uploaded to `s3://portal-source-maps/<product>/<build_hash>/` at CI time.

**EVTX** — Windows Event Log binary file format (`.evtx`). The desktop agent exports events as **JSONL** via `Get-WinEvent | ConvertTo-Json` (or `python-evtx` server-side). The parser consumes the JSONL, not the binary EVTX.

**JSONL** (JSON Lines) — Newline-delimited JSON. One object per line. The format we use for Windows Event Log export and macOS Unified Log export, because it streams.

**macOS Unified Logging** — Apple's structured logging system (`os_log`, `OSLog`). Exported via `log show --style json` for ingestion. Fields: `subsystem`, `category`, `messageType`, `eventMessage`, `timestamp`.

**PDB** — Microsoft program database (`*.pdb`). Equivalent of dSYM for Windows. Required to resolve native stack frames. Uploaded to `s3://portal-source-maps/` at CI time.

**Raw text** — Free-form `app.log` (and variants — `installer.log`, `crash.txt`). The least structured input; the parser uses regexes for timestamps, levels, error codes, stack frames.

**syslog / journald** — Unix-style log streams. **Not supported** by this portal — endpoints are Windows/macOS workstations, not Linux servers.

**Windows Event Log** — The OS-level event store on Windows. Channels: `Application`, `System`, `Security`. Records have `EventID`, `ProviderName`, `Level`, `Message`, `TimeCreated`. See [04-parsing.md](architecture/04-parsing.md).

---

## ITSM (IT Service Management)

**Connector Hub** — see [services](#services-in-this-repository).

**ITSM** — Generic acronym for tools like Jira and Salesforce Service Cloud — ticket lifecycle, SLA, assignees. The portal owns the *Issue*; ITSM owns the *ticket*. Two different things.

**Jira API token** — Atlassian-issued long-lived token tied to a user account and email. POC authentication mode. Simpler than OAuth 3LO; less suitable for multi-tenant production. See [PLAN.md §3](../PLAN.md#3-itsm--jira-poc).

**Label dedup** — Strategy for avoiding duplicate Jira tickets. Each portal *Issue* maps to a Jira label like `portal-error:<bucket>`. Before creating a ticket, connector-hub searches by label; if found, returns the existing URL. Survives DB loss because Jira is the source of truth for label state.

**Webhook** — Outbound HTTP POST from Jira (or any system) on state change. Not used in this POC because local Docker has no public ingress; production deployment would add a webhook listener in connector-hub.

---

## C++ desktop specifics

**Breakpad** — Older Google crash-reporting library. The standalone `log-collector`'s minidump capture path is Breakpad/Crashpad-shaped but not fully wired in the POC (`persist_crash_artifact`).

**Crashpad** — Newer Google crash-reporting library (successor to Breakpad). Tracks crashes out-of-process so the crashed app does not need to do anything itself. On the roadmap for full integration.

**fork+exec** — Unix process model used by `log_collector_lib` to launch the standalone `log-collector` from the product app. On Windows, the equivalent is `CreateProcess`. Either way the product app spawns a separate executable — no DLL injection, no shared address space.

**ProfileLoader** — Class in `log-collector` that reads `portal-collector-profile.json` at startup. Lives **only** in the collector process — product apps must not load profile JSON themselves.

**REPORT_ERROR / LOG_INFO** — Macros provided by `log_collector_lib` for product apps. Internally write a trigger file and spawn the collector.

**spool dir** — Per-user temp directory where the collector buffers payloads when the network is unavailable. A scheduled task (`portal-spool-scheduler`) flushes pending payloads later.

---

## How this glossary stays accurate

Whenever a PR introduces a new acronym, tool, or domain concept that another engineer would not recognise:

1. Add a single-line entry to this file under the right section.
2. Link from the relevant architecture doc to the glossary entry (anchor: `glossary.md#term-name`).
3. Audit happens during code review — reviewers reject PRs that introduce undefined acronyms.

See also:

- [architecture/00-index.md](architecture/00-index.md) — full product / data design
- [internal-docs/00-index.md](internal-docs/00-index.md) — design patterns catalogue
- [internal-docs/20-textbook-narrative.md](internal-docs/20-textbook-narrative.md) — long-form story
- [internal-docs/21-comparison-with-elk-sentry.md](internal-docs/21-comparison-with-elk-sentry.md) — how this compares to Sentry / ELK / Splunk / Datadog / Loki
- [PLAN.md](../PLAN.md) — done vs not
