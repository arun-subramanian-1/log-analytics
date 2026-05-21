# PANW Log Analytics Portal — Agent Guardrails

## Architecture invariants (non-negotiable)

1. **`log_collector_lib` is lightweight, spawn-first today** — writes a trigger file and `fork+exec`s `log-collector`. No profile JSON, no curl, no `ClientContext` in the lib (may grow other helpers later).
2. **Product apps never read install profile** — only the spawned `log-collector` process loads `portal-collector-profile.json` via `ProfileLoader`.
3. **Client never sends portal `case_id` on Lane B** — sends `error_id` + `error_instance_id`; server assigns `case_id` via `find-or-create-for-error`. Jira/SF ids are separate (Connector Hub). See `docs/architecture/15-case-id-vs-itsm-ids.md`.
4. **No `poc_support_case_id`** — removed; do not reintroduce client-side case IDs.
5. **Ingestion must throttle** — every `POST /api/v1/errors` consults `throttling.py`; return `collect | count_only`.
6. **Product constants come from install profile** — never hardcode `product_id`, version, SKU in product app C++.
7. **Caller `commit_sha` / `build_hash` come from the calling product binary**, not the collector profile. Injected via `target_compile_definitions PORTAL_PRODUCT_*`, registered via `log_collector_lib::init(ProductIdentity{...})`, and threaded through the trigger file (`caller_commit_sha`, …). The collector is shared across binaries; its install profile cannot carry per-product SHAs. Do not reintroduce `commit_sha` / `build_hash` in `InstallProfile` or `portal-collector-profile.json`.
8. **`source_url_template` is server-side, per (tenant, product).** Lives in `services/ingestion/config/source_url_templates.yaml`; resolved by `app.throttling.resolve_source_url`. Never ship the template in a client install JSON or in `ClientContext`.
9. **Collector never talks to S3, Kafka, or Postgres directly** — it only speaks HTTP to the ingestion service. No AWS SDK / boto in `clients/cpp/`. The only allowed collector endpoints are the six listed in `docs/architecture/12-client-process-model.md` ("Network egress invariant"). The Ed25519 public key embedded in the collector is for *verification*, not authentication.
10. **`device_id` is installer-generated** — written into `portal-collector-profile.json`; collector reads it into `ClientContext`. Do not require a bootstrap `/agent/register` round-trip to mint UUIDs on the Lane B path.
11. **`user.reported.*` is Lane B** — user-initiated "Report a problem" reports use the same `POST /api/v1/errors` contract (`REPORT_USER_ISSUE` macro); server matches reverse-payload + KB playbooks for the namespace. Do not invent a third ingest lane.

## C++ layout

| Component | Path | Role |
|-----------|------|------|
| Product lib | `clients/cpp/log-collector-lib/` | Macros + spawn (`log_collector_lib`) |
| Collector process | `clients/cpp/log-collector/` | Executable; sources under `src/internal/` |
| Product apps | `clients/cpp/workspace-desktop/`, `insights-desktop/` | Link `log_collector_lib` only |

## Server contract (`POST /api/v1/errors`)

- Request: `{ report, client_context }` — **no case_id**
- Response: `{ case_id, throttle, jira_url, source_url, reverse_payload_url }`
- Reverse payload: signed manifest at `GET /api/v1/reverse-payload-manifests/{id}` (Ed25519); collector verifies with `REVERSE_PAYLOAD_ED25519_PUBLIC_KEY`

## PLAN.md (required)

**[PLAN.md](PLAN.md)** is the single checklist for done vs not done. When you implement or defer a feature:

1. Mark `[x]` or `[ ]` in the right section of `PLAN.md`
2. Bump the *Last updated* date
3. Do not claim “done” in chat without updating `PLAN.md`

## Documentation sync (required)

When a change affects architecture, APIs, client/server contracts, or C++ process model:

1. Update **[PLAN.md](PLAN.md)** (status checkbox)
2. Update the relevant `docs/architecture/*.md` and ADRs under `docs/adr/`
3. Update `clients/cpp/README.md` if client integration changes
4. Update `.cursor/skills/cpp-log-collector/` or `server-ingestion-contract/` if workflow changes
5. Update **`presentations/system-design.html`** — the running interview deck. This is bidirectional: edits to the deck that change a claim must also flow back into the architecture markdown and `PLAN.md`. See `.cursor/rules/03-presentation-sync.md` for what counts as "affecting design" and which slides to touch.
6. Do not leave "Planned" markers in docs for code that is already implemented

## Test coverage on change (required)

When you **touch application source** (Python `app/`, C++ `src/`, shared packages, frontend components):

1. **Add or update unit tests** in the same change — same PR, same agent session.
2. **Run tests with coverage** for that component; repo gate is **95%** line coverage (`./scripts/test-all.sh`, or per-service `pytest --cov-fail-under=95`).
3. Map tests to the module you changed (e.g. new `app/foo.py` → `tests/test_foo.py` or extend an existing test file).

| Stack | Test location | Quick run |
|-------|---------------|-------------|
| Python service | `services/<name>/tests/` | `cd services/<name> && PYTHONPATH=. pytest --cov=app --cov-fail-under=95` |
| shared-python | `packages/shared-python/tests/` | pytest from package dir |
| C++ | `clients/cpp/<target>/tests/` | `ctest` in `clients/cpp/build` |
| Frontend | colocated `*.test.ts` | `npm test` in app package |

Do not ship logic changes that lower coverage below the gate or leave new branches untested.

## Build & test

```bash
cd clients/cpp && cmake -B build -DPORTAL_BUILD_TESTS=ON && cmake --build build
./scripts/test-all.sh   # from repo root
```

## Docs index

- [12-client-process-model.md](docs/architecture/12-client-process-model.md) — spawn, internal layout, spool/Crashpad future
- [13-throttling-and-server-case-id.md](docs/architecture/13-throttling-and-server-case-id.md)
- [15-case-id-vs-itsm-ids.md](docs/architecture/15-case-id-vs-itsm-ids.md)
- ADRs: `docs/adr/004-*`, `005-*`, `006-*`

## Common mistakes to avoid

- Putting `ProfileLoader` or HTTP in `log_collector_lib` or product apps
- Linking `log_collector_internal` from product apps
- Accepting `case_id` in Lane B ingestion body
- Skipping throttle check on error ingest
- Putting `commit_sha`, `build_hash`, or `source_url_template` in `InstallProfile` / `portal-collector-profile.json`
- Linking an AWS SDK (or any S3/Kafka/Postgres client) into `clients/cpp/`
- Minting `device_id` via `/agent/register` on the C++ Lane B path — use installer profile field instead
- Adding a third ingest lane for user reports — use `user.reported.*` on Lane B + reverse-payload
- Editing code without updating affected design docs
- Changing `app/` or `src/` without adding/updating unit tests and running the coverage gate
