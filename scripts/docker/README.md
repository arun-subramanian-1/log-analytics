# Docker: build and run the portal

## One-page cheat sheet

**Always use both compose files:** `-f docker-compose.yml -f docker-compose.apps.yml`  
(`docker-compose.apps.yml` alone fails — it references `kafka`, `postgres`, etc. from the infra file.)

| Goal | Command (from repo root) |
|------|---------------------------|
| **Full deploy** (infra + migrate + all apps) | `cd scripts/docker && ./compose-up.sh` |
| **Migrations only** | `cd scripts/docker && ./migrate.sh` |
| **Redeploy apps after code changes** | `cd scripts/docker && ./redeploy-apps.sh` |
| **Rebuild one service** | `source scripts/docker/env.sh` then `docker compose -f docker-compose.yml -f docker-compose.apps.yml up -d --build <service>` |
| **Stop everything** | `cd scripts/docker && ./compose-down.sh` |

Remote Docker: `cd scripts/docker`, copy `remote.env.example` → `remote.env`, then the same scripts (they load your context via `lib.sh`).

**Why did `run … alembic` start uvicorn and hang?** Old images always run `portal-entrypoint.sh` → uvicorn. `migrate.sh` uses `--entrypoint alembic` so migrations finish without that hang. If a run is stuck on uvicorn logs, press **Ctrl+C**, pull latest scripts, and run `./migrate.sh` again.

**Web UI** is not in Docker: `cd apps/web && npm run dev` → http://localhost:5173

---

Two ways to run the stack:

| | **Local Docker** | **Remote Docker** |
|---|------------------|-------------------------------------|
| **Daemon** | This machine (`default` / `desktop-linux`) | Remote host via **Docker context** |
| **Build images** | `docker compose … --build` or `scripts/build/build-docker-images.sh` | `scripts/docker/build-all.sh` |
| **Start stack** | `docker compose` from repo root | `scripts/docker/compose-up.sh` |
| **Stop stack** | `docker compose … down` | `scripts/docker/compose-down.sh` |
| **URLs** | `http://localhost:8000` (BFF), etc. | `http://<remote-host>:8000` (LAN hostname/IP) |
| **Web UI** | Not in Compose — run `apps/web` locally (see below) | Same — Vite on your laptop pointing at remote BFF |

Both modes use the same compose files:

- `docker-compose.yml` — Postgres, Redis, Kafka, OpenSearch (+ Dashboards), LocalStack (+ S3 browser), Adminer
- `docker-compose.apps.yml` — BFF + microservices

**Admin UIs included in the infra compose** (`docker-compose.yml`):

| Tool | URL | What it shows |
|------|-----|---------------|
| Adminer | http://localhost:8080 | Postgres tables (cases, error_case_mappings, external_tickets, devices, audit_logs…) |
| OpenSearch Dashboards | http://localhost:5601 | Normalized events written by the correlation worker (`events-{tenant}` indices). Discover view → KQL queries |
| S3 Browser (`cloudlena/s3manager`) | http://localhost:8334 | LocalStack S3 buckets — `portal-raw-logs/<tenant>/raw/<case>/<batch>` and `portal-artifacts/` |

S3 buckets are created by the **`localstack-buckets`** one-off service (inline in `docker-compose.yml`). `compose-up.sh` runs this after infra starts. LocalStack also runs `scripts/bootstrap/01-s3-buckets.sh` on first boot via `ready.d`.

**If you see** `ensure-localstack-s3.sh: is a directory` — Docker previously created empty folder stubs when bind-mounting script *files* that did not exist yet. `localstack-buckets` no longer bind-mounts those paths. On the Docker host, remove ghosts and restore files if you still need the standalone script:

```bash
rm -rf scripts/ensure-localstack-s3.sh scripts/localstack-init.sh
git checkout -- scripts/ensure-localstack-s3.sh scripts/localstack-init.sh
chmod +x scripts/ensure-localstack-s3.sh scripts/localstack-init.sh scripts/bootstrap/01-s3-buckets.sh
docker compose -f docker-compose.yml run --rm localstack-buckets
```

---

## Local Docker (this machine)

### Prerequisites

- Docker Desktop (or Engine) **running on this machine**
- Context: default local daemon

```bash
docker context use desktop-linux   # or default
docker info                        # must show Client + Server
```

### Build and run (recommended)

From the **repo root**:

```bash
# 1) Infrastructure (Postgres, Kafka, Redis, OpenSearch, LocalStack)
docker compose -f docker-compose.yml up -d

# 1b) S3 buckets for raw logs / artifacts (idempotent one-off)
docker compose -f docker-compose.yml run --rm localstack-buckets

# 2) Wait for Postgres, then apps (builds images on first run)
docker compose -f docker-compose.yml -f docker-compose.apps.yml up -d --build

# Status
docker compose -f docker-compose.yml -f docker-compose.apps.yml ps
```

### Stop

```bash
docker compose -f docker-compose.yml -f docker-compose.apps.yml down
```

### Optional: pre-build all service images

```bash
./scripts/build/build-docker-images.sh
# Tags: portal/<service>:local
```

Or build everything (native + Docker):

```bash
./scripts/build-all.sh --docker
```

### Access (local)

| Service | URL |
|---------|-----|
| BFF API | http://localhost:8000/docs |
| Ingestion | http://localhost:8001 |
| Case management | http://localhost:8002 |
| Adminer (Postgres) | http://localhost:8080 |
| **OpenSearch Dashboards** | http://localhost:5601 — Discover → pick `events-*` index |
| **S3 Browser** (LocalStack) | http://localhost:8334 — browse `portal-raw-logs`, `portal-artifacts` |
| LocalStack S3 endpoint | http://localhost:4566 |

### Web UI (local)

Backend runs in Docker; the React app is **not** in `docker-compose.apps.yml`. On your machine:

```bash
cd apps/web && npm install && npm run dev
```

Open http://localhost:5173 (Vite proxies to BFF at `localhost:8000`).

### Hybrid: deps in Docker, services on host

See root [README.md](../../README.md) and [docs/runbooks/local-ollama-localstack.md](../../docs/runbooks/local-ollama-localstack.md):

```bash
docker compose up -d          # infra only
make migrate && make dev      # Python services + web on host
```

---

## Remote Docker

Build and run on a **remote daemon** from your laptop using a **named Docker context** — same idea as `docker context use remote-docker`.

### Prerequisites

1. **Docker Desktop** running on the remote machine.
2. **SSH** from laptop to remote works: `ssh remote-host` (or your `Host` alias).
3. **Remote `docker` on PATH for non-interactive SSH** (required for contexts):

   On the **remote Mac**, add to `~/.zshenv` (not only `~/.zshrc`):

   ```bash
   export PATH="/usr/local/bin:/opt/homebrew/bin:$PATH"
   ```

   Symlinks under `/usr/local/bin/docker` are fine; SSH must see that directory. Verify from the laptop:

   ```bash
   ssh -T remote-host 'which docker'   # → /usr/local/bin/docker
   docker context use remote-docker
   docker info                      # must show Client + Server
   ```

4. Create a context once (if missing):

   ```bash
   # Prefer SSH Host alias from ~/.ssh/config (applies IdentitiesOnly, etc.)
   docker context create remote-docker --docker "host=ssh://remote-host"

   # Or explicit user@host
   docker context create remote-docker --docker "host=ssh://YOUR_USER@remote-host.local"
   ```

### Setup (one time per machine)

```bash
cd scripts/docker
cp remote.env.example remote.env
# Edit: DOCKER_CONTEXT=remote-docker (must match your context name)
./setup-remote.sh
```

**`remote.env` is personal** (gitignored). Copy from `remote.env.example` once, then set **your** context name and host (e.g. `mac-studio-remote` + `mac-studio.local`). Docs use placeholders like `remote-host.local`; do not overwrite a working `remote.env`.

`remote.env` sets `DOCKER_CONTEXT` for all scripts. You do **not** need `DOCKER_HOST` when using a context.

**Jira Cloud (optional)** — add to `remote.env` (see `remote.env.example`). Loaded by `env.sh` / `lib.sh` and passed to `connector-hub` on `compose-up.sh`:

| Variable | Example |
|----------|---------|
| `JIRA_BASE_URL` | `https://your-domain.atlassian.net` |
| `JIRA_EMAIL` | Atlassian account email |
| `JIRA_API_TOKEN` | API token (not your password) |
| `JIRA_PROJECT_KEY` | `EAR` |
| `JIRA_ISSUE_TYPE` | `Bug` |

```bash
# zsh — verify vars before compose
source scripts/docker/env.sh
echo "$JIRA_BASE_URL"
```

### Build all images on the remote host

```bash
cd scripts/docker
./build-all.sh
```

Images are tagged `portal/<service>:0.1.0` on the **remote** daemon (see `IMAGE_REGISTRY` / `IMAGE_TAG` in `remote.env`).

### Run the app (after images are built)

From `scripts/docker` (uses your `remote.env` — context + remote daemon):

```bash
./compose-up.sh
```

This will:

1. Start **infra** on the remote host: Postgres, Redis, Kafka, OpenSearch, LocalStack (`docker-compose.yml`)
2. Wait for Postgres
3. Start **apps**: BFF + all microservices (`docker-compose.apps.yml`, `--build` if needed)

### Service logs on disk (survives container restart)

Each app container bind-mounts **`logs/docker/<service>/`** on the host (repo root). Uvicorn/worker stdout is appended to **`app.log`**.

| Service | Host log file |
|---------|----------------|
| ingestion | `logs/docker/ingestion/app.log` |
| case-management | `logs/docker/case-management/app.log` |
| connector-hub | `logs/docker/connector-hub/app.log` |
| bff | `logs/docker/bff/app.log` |
| … | `logs/docker/<service-name>/app.log` |

```bash
# From repo root — follow ingestion (e.g. agent/register, POST /errors)
tail -f logs/docker/ingestion/app.log

# After compose up / restart, old lines remain in app.log; new run appends a "starting" banner
grep -i "agent/register" logs/docker/ingestion/app.log
```

`logs/docker/` is gitignored (except `.gitignore`). On **remote** Docker (`mac-studio-remote`), bind mounts use paths on the **Mac Studio** — clone the repo there at the same path, or rely on `docker compose logs <service>`.

Entrypoint scripts are **baked into images** (not bind-mounted); rebuild after changing `scripts/docker/portal-entrypoint.sh`.

`docker compose logs ingestion` still works; file logs are easier to search across restarts.

**Parser / correlation flow** (after rebuild `parser-worker` and `correlation-worker`):

```bash
docker --context mac-studio-remote compose -f docker-compose.yml -f docker-compose.apps.yml \
  logs parser-worker --tail 50
docker --context mac-studio-remote compose -f docker-compose.yml -f docker-compose.apps.yml \
  logs correlation-worker --tail 50
```

Look for: `log.batch.received` → `published log.batch.parsed` → `log.batch.parsed` → `opensearch indexed` → `case status -> analyzing`.

### App containers exit immediately (`Exited (0)`)

If `docker compose ps` shows only infra (postgres/kafka/…) but apps **Started** then disappear:

1. **Rebuild** after entrypoint fixes: `docker compose -f docker-compose.yml -f docker-compose.apps.yml up -d --build`
2. Check status: `docker compose … ps -a` — apps should stay **Up**
3. Logs: `docker compose … logs bff --tail 50` or `logs/docker/bff/app.log` on the daemon host

Common causes: bind-mounting `service-entrypoint.sh` from a host that does not have the repo (empty script → instant exit); `exec uvicorn | tee` in entrypoint (fixed in `portal-entrypoint.sh`).

Check status (from repo root; use bash to load `lib.sh` if you are on zsh):

```bash
cd scripts/docker && bash -c 'source lib.sh && docker compose -f ../../docker-compose.yml -f ../../docker-compose.apps.yml ps'
```

Stop everything:

```bash
./compose-down.sh
```

**Note:** `build-all.sh` pre-tags images as `portal/*:0.1.0`. Compose still builds/starts from Dockerfiles unless you wire `image:` in compose — `compose-up.sh` is what actually **runs** the stack.

### Rebuild and redeploy (only what changed)

After code changes, you usually **do not** need `./build-all.sh` or a full teardown. Compose rebuilds changed image layers and recreates those containers.

**1. Load remote env (zsh):**

```bash
cd scripts/docker
source env.sh
cd ../..   # repo root
```

**2. Rebuild specific services** (from repo root):

```bash
docker compose -f docker-compose.yml -f docker-compose.apps.yml up -d --build bff
docker compose -f docker-compose.yml -f docker-compose.apps.yml up -d --build resolution resolution-worker
```

| If you changed… | Rebuild these compose services |
|-----------------|--------------------------------|
| `apps/bff` | `bff` |
| `services/case-management` | `case-management` (+ run migrations below if schema changed) |
| `services/ingestion` | `ingestion` |
| `services/connector-hub` | `connector-hub` |
| `services/knowledge-base` | `knowledge-base` |
| `services/resolution` | `resolution`, `resolution-worker` |
| `services/diagnostic` | `diagnostic`, `diagnostic-worker` |
| `services/notification` | `notification` |
| `services/auth-adapter` | `auth-adapter` |
| `services/parser` | `parser-worker` |
| `services/correlation` | `correlation-worker` |
| `packages/shared-python` | All Python app services (or run full redeploy below) |

**3. Full app redeploy** (infra + migrations + all apps, uses build cache):

```bash
cd scripts/docker
./compose-up.sh
```

**4. DB migrations** (after schema changes):

```bash
cd scripts/docker && ./migrate.sh
```

**5. Web UI (`apps/web`)** — not in Docker. On your laptop:

```bash
cd apps/web && npm run dev
```

Restart Vite after `vite.config.ts` proxy changes. Point `/api` at your remote BFF (e.g. `http://mac-studio.local:8000`).

**6. Verify:**

```bash
docker compose -f docker-compose.yml -f docker-compose.apps.yml ps
curl -s http://<your-remote-host>:8000/health
```

### Access (remote)

Replace `remote-host.local` with your actual hostname or LAN IP if different:

| Service | URL |
|---------|-----|
| BFF API | http://remote-host.local:8000/docs |
| Ingestion | http://remote-host.local:8001 |
| **Adminer** (Postgres UI) | http://remote-host.local:8080 |

**Adminer login:** System **PostgreSQL**, Server **postgres**, Username **portal**, Password **portal**, Database **portal**.

To remove test rows (e.g. `demo-laptop` from an earlier API test):

```sql
DELETE FROM devices WHERE hostname = 'demo-laptop';
```

Ports are published on the **remote** host; reach them from any machine on the same network.

### Web UI against remote BFF

Vite proxies `/api` to the BFF (`apps/web/vite.config.ts`, default `http://localhost:8000`). For a remote stack, temporarily point the proxy at the remote host, then run the dev server on your laptop:

```ts
// apps/web/vite.config.ts — server.proxy["/api"].target
target: "http://remote-host.local:8000",
```

```bash
cd apps/web && npm run dev
```

Open http://localhost:5173 on your laptop; API calls go to the remote BFF.

### Stop remote stack

```bash
./compose-down.sh
```

### Switch back to local Docker

```bash
docker context use desktop-linux   # or default
docker info
```

Then use the [Local Docker](#local-docker-this-machine) commands above.

### One-off remote commands

Scripts export `DOCKER_CONTEXT` from `remote.env`.

**zsh (Oh My Zsh): use `env.sh` only — do not `source lib.sh`:**

```bash
cd scripts/docker
source env.sh
docker compose -f ../../docker-compose.yml -f ../../docker-compose.apps.yml ps
```

**Bash helpers + connectivity check:**

```bash
bash -c 'source scripts/docker/lib.sh && check_remote && docker compose ps'
```

`lib.sh` enables `set -u` only when bash *executes* it as a script. Sourcing `lib.sh` from zsh used to turn on `set -u` and break OMZ (`_omz_async_functions: parameter not set`).

Or set the CLI default: `docker context use remote-docker`.

---

## SSH troubleshooting

If `docker info` shows **Context: remote-docker** but **Server:** fails, fix SSH before Docker.

### “Too many authentication failures”

Limit keys in `~/.ssh/config`:

```sshconfig
Host remote-host
  HostName remote-host.local
  User YOUR_USER
  IdentityFile ~/.ssh/id_ed25519
  IdentitiesOnly yes
  PreferredAuthentications publickey
```

Test: `ssh remote-host` (must work without Docker).

### Prefer stable IPv4 (optional)

```sshconfig
Host remote-host
  HostName 192.168.1.50
  ...
```

### Recreate context after SSH config works

```bash
docker context rm remote-docker
docker context create remote-docker --docker "host=ssh://remote-host"
docker context use remote-docker
docker info
```

Use the **Host alias** from `~/.ssh/config` so SSH options apply.

### `command not found: docker` (SSH works, Server fails)

```text
ssh … remote-host docker system dial-stdio … exit status 127
stderr=zsh:1: command not found: docker
```

Non-interactive SSH does not load `~/.zshrc`. On the **remote Mac**:

```bash
echo 'export PATH="/usr/local/bin:/opt/homebrew/bin:$PATH"' >> ~/.zshenv
```

Ensure Docker Desktop is running, then from the laptop:

```bash
ssh -T remote-host 'which docker'
docker info
```

### Password-only login

Use keys for non-interactive Docker, or log in once: `ssh YOUR_USER@remote-host.local`.

---

## Legacy: `DOCKER_HOST` only (no context)

If `DOCKER_CONTEXT` is empty in `remote.env`, scripts fall back to `REMOTE_DOCKER_HOST` / `DOCKER_HOST` (`tcp://` or `ssh://`). Prefer contexts for consistency with the Docker CLI.

---

## OpenTelemetry on Docker stack

Set in `docker-compose.apps.yml` or host env:

```bash
OTEL_TRACES_EXPORTER=console
# or with Tempo on the same host:
OTEL_EXPORTER_OTLP_ENDPOINT=http://tempo:4318
OTEL_TRACES_EXPORTER=otlp
```

See [docs/architecture/11-opentelemetry.md](../../docs/architecture/11-opentelemetry.md).
