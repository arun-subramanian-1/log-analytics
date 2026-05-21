# Log Analytics & Resolution Portal

**Implementation status (done vs todo): [PLAN.md](PLAN.md)** — update this when you ship work; don’t rely on chat history alone.

**Unsure what a term means?** → [docs/glossary.md](docs/glossary.md) — every acronym, tool, and domain concept in one place.

Production-grade portal for ingesting enterprise desktop logs (Windows Event Log, macOS Unified Log, raw text), correlating failures to application source logic, delivering known-issue resolutions, and AI-assisted diagnostic collection for unknown failures.

## Architecture

- **Frontend:** React + Vite (`apps/web`)
- **BFF:** FastAPI (`apps/bff`)
- **Microservices:** Python FastAPI + Kafka workers (`services/*`)
- **Agents:** Rust core with Windows/macOS wrappers (`agents/*`)
- **Infra:** Terraform (AWS) + Helm (EKS)

## Docker: build and run the stack

Full guide: **[scripts/docker/README.md](scripts/docker/README.md)** (local vs remote, ports, web UI, SSH fixes).

### Deploy everything (one command)

```bash
cd scripts/docker && ./compose-up.sh    # infra + migrations + all apps (local or remote context)
```

After code changes: `cd scripts/docker && ./redeploy-apps.sh`  
Migrations only: `cd scripts/docker && ./migrate.sh`

Always use **both** compose files together; `docker-compose.apps.yml` alone is invalid (missing `kafka`, `postgres`, …).

### Local Docker (this machine)

```bash
docker context use desktop-linux   # or default
cd scripts/docker && ./compose-up.sh
```

- BFF: http://localhost:8000/docs  
- Web UI: `cd apps/web && npm run dev` → http://localhost:5173  
- Adminer (Postgres): http://localhost:8080  
- OpenSearch Dashboards: http://localhost:5601 *(Discover → `events-*`)*  
- S3 browser (LocalStack): http://localhost:8334  

Stop: `docker compose -f docker-compose.yml -f docker-compose.apps.yml down`

### Remote Docker

```bash
cd scripts/docker
cp remote.env.example remote.env   # once: set YOUR context + host (gitignored)
./setup-remote.sh
./compose-up.sh                    # first time / full stack (infra + apps + migrations)
```

**Redeploy after code changes** (rebuild only what changed):

```bash
cd scripts/docker && source env.sh && cd ../..
docker compose -f docker-compose.yml -f docker-compose.apps.yml up -d --build bff   # example
# or: cd scripts/docker && ./compose-up.sh
```

See [scripts/docker/README.md](scripts/docker/README.md#rebuild-and-redeploy-only-what-changed) for per-service names and migrations.

- BFF: `http://<your-remote-host>:8000` (e.g. `http://mac-studio.local:8000`)  
- Postgres UI (Adminer): `http://<your-remote-host>:8080` — user/password/db: `portal` / `portal` / `portal`, server: `postgres`  
- Web UI: `cd apps/web && npm run dev` → http://localhost:5173 (not in Docker)  
- Requires remote `~/.zshenv` with `/usr/local/bin` on `PATH` for SSH (see README)  

Switch back to local: `docker context use desktop-linux`

## Quick start (native / hybrid, no AWS account)

Use **LocalStack** for S3 and **Ollama** for diagnostic AI (same code paths as Bedrock in production). See [docs/runbooks/local-ollama-localstack.md](docs/runbooks/local-ollama-localstack.md).

**Option A — infra in Docker, apps on host:**

```bash
docker compose up -d              # Postgres, Redis, Kafka, LocalStack only
ollama pull llama3.2              # local LLM
cp .env.example .env
make install && make migrate && make dev
```

**Option B — full stack in Docker:** see [Docker: build and run](#docker-build-and-run-the-stack) above.

Open http://localhost:5173 for the web UI (when running `apps/web`). API docs: http://localhost:8000/docs

## OpenTelemetry

Services export traces via **OTLP** when `OTEL_EXPORTER_OTLP_ENDPOINT` is set; FastAPI and BFF httpx calls are auto-instrumented. See [docs/architecture/11-opentelemetry.md](docs/architecture/11-opentelemetry.md).

## C++ desktop clients (demo)

Minimal **workspace-desktop** and **insights-desktop** apps link **`log_collector_lib`** (spawn-only) and fork **`log-collector`** for Lane B errors and log capture. See [clients/cpp/README.md](clients/cpp/README.md).

```bash
cd clients/cpp
cmake -B build -DPORTAL_BUILD_TESTS=ON
cmake --build build
export INGESTION_URL=http://localhost:8001
./build/workspace-desktop/workspace-desktop
./build/insights-desktop/insights-desktop
```

## Tests and coverage

```bash
pip install -r requirements-dev.txt
make install   # service deps
pytest -q      # quick: shared + parser + all service health tests
./scripts/test-all.sh        # tests + per-component reports (fails if coverage < 95%)
./scripts/open-coverage.sh   # open unified dashboard
```

**Coverage gate:** `./scripts/test-all.sh` enforces **95% minimum line coverage** per Python component (`pytest --cov-fail-under`), frontend (`vitest` thresholds), and C++ client targets (`lcov`). Override for local experiments: `COVERAGE_MIN_PCT=90 ./scripts/test-all.sh`.

**C++ coverage:** requires `lcov` and `genhtml` (`brew install lcov`), CMake build with `-DPORTAL_ENABLE_COVERAGE=ON`, and ctest run (done automatically in `test-all.sh`).

| Path | Contents |
|------|----------|
| `coverage/index.html` | **Hub** — Python, C++ clients, frontend |
| `coverage/python/index.html` | **All Python** services + combined test log |
| `coverage/cpp/index.html` | **All C++ clients** + combined ctest log |
| `coverage/python/<component>/` | pytest HTML + `coverage.xml` + `junit.xml` |
| `coverage/frontend/web/` | Vitest v8 coverage |
| `coverage/cpp/clients/html/` | Merged client library + desktop apps (needs `lcov`) |

## Repository layout

See [docs/adr/001-monorepo-structure.md](docs/adr/001-monorepo-structure.md).

## AI agents in the workflow

When playbook rules do not match, **resolution** escalates to a **multi-agent diagnostic pipeline** (triage → root cause → collection). Analysts can also use a **copilot** via `POST /api/v1/cases/{id}/ask`. See [docs/internal-docs/19-ai-agents-workflow.md](docs/internal-docs/19-ai-agents-workflow.md).

## Design patterns (internal)

**[docs/internal-docs/00-index.md](docs/internal-docs/00-index.md)** — BFF, event streaming, Strategy, Repository, Adapter, Chain of Responsibility, Observer/SSE, Saga, Factory, CQRS, and C++ patterns with code pointers.

## Questions — answered

The scenario in [interview-question.txt](interview-question.txt) (automated troubleshooting + smart diagnostic for unknown failures) is answered end-to-end in **[docs/interview-answer.md](docs/interview-answer.md)** with code pointers. Supporting:

- **[docs/architecture/16-pipeline-internals.md](docs/architecture/16-pipeline-internals.md)** — how parser / NormalizedEvent / correlation / signature builder / resolution are built
- **[docs/architecture/17-knowledge-base.md](docs/architecture/17-knowledge-base.md)** — how the KB is built and stays accurate

## Architecture (correlation / resolution)

Start at **[docs/architecture/00-index.md](docs/architecture/00-index.md)** — split design docs covering:

- **Dual ingest:** Lane A (log streaming → auto signature) and Lane B (client `error_id` + supporting logs)
- **ClientContext:** product, version, date, sku, license_id, layout, and more
- **Storage:** S3, OpenSearch, PostgreSQL, Kafka retention paths
- **Correlation improvements:** kNN, co-occurrence, burst detection, Lane A+B merge
- **Full ITSM:** bidirectional Jira + Salesforce (Connector Hub)
- **Version policy:** 1.4 actionable vs 1.5 regression

## License

Proprietary — interview / demo project.
