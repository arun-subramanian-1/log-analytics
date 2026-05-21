# Client Process Model

[← Index](./00-index.md)

## Split process

| Component | Runs in | Responsibility |
|-----------|---------|----------------|
| `log_collector_lib` | Product app | Macros, trigger file, `fork+exec` (may grow beyond spawn) |
| `log-collector` | Child process | Profile, capture, upload, reverse-payload |

Product apps **must not** load install profile JSON or call ingestion HTTP APIs directly.

## Source layout (`log-collector`)

```
clients/cpp/log-collector/
  main.cpp
  src/internal/                    # all collector implementation
  include/log_collector/internal/
  config/portal-collector-profile.json
```

## Network egress invariant (security)

The collector speaks HTTP(S) only to the ingestion service. All storage IAM lives on the server.

Allowed collector HTTP egress:

| Method + path | Purpose |
|---|---|
| `POST /api/v1/agent/register` | Device registration |
| `POST /api/v1/agent/heartbeat` | Liveness |
| `POST /api/v1/errors` | Lane B handshake (case_id + throttle) |
| `POST /api/v1/batches/upload` | Lane A log / crash upload (multipart) |
| `GET  /api/v1/reverse-payload-manifests/{id}` | Signed diagnostic manifest |
| `POST /api/v1/collection/{request_id}/artifact` | Reverse-payload artifact upload |

The client carries no AWS / Kafka / Postgres credentials. The embedded Ed25519 public key is for verification only. Direct S3/Kafka/Postgres usage in `clients/cpp/` is enforced against by `scripts/guards/no-direct-s3-in-cpp.sh`. Rationale: the endpoint runs untrusted in customer environments; granting it object-store credentials would be an exfiltration risk and would tie tenant isolation to client correctness.

## Trigger file schema

Key-value lines in `$TMP/portal_trigger_XXXXXX`:

- `parent_pid`, `parent_exe`, `severity`, `error_id`, `file`, `line`, `func`, `message`
- `error_instance_id` (UUID)
- `caller_product`, `caller_version`, `caller_commit_sha`, `caller_build_hash` — identity of the product binary that linked `log_collector_lib`, populated by `log_collector_lib::init(ProductIdentity{...})` and preferred by the collector over the install profile
- `profile_env_hint=PORTAL_COLLECTOR_PROFILE`

## Parent capture (POC)

- macOS: `sample <pid> 1 -mayDie`
- Linux: `eu-stack` / `gdb -batch`
- Windows: `MiniDumpWriteDump` — **planned**

### Crashpad/Breakpad

**POC:** `persist_crash_artifact()` writes stack/capture to spool `artifacts/`; `REPORT_FATAL` uploads as `crash_dump`. macOS uses `sample`; Linux `eu-stack`/`gdb`.

**Future:** Out-of-process Crashpad handler for production minidumps.

## Temp-dir spool + scheduled uploader

```mermaid
flowchart LR
  App --> Lib[log_collector_lib]
  Lib -->|write envelope| Spool[(OS app temp / spool)]
  Lib -->|optional immediate spawn| Coll[log-collector]
  Sched[portal-spool-scheduler] -->|drain spool| Coll
  Coll --> Ingest[Ingestion API]
```

**POC:** lib copies trigger to spool and spawns collector by default (`PORTAL_SPAWN_COLLECTOR=1`). Set `PORTAL_SPAWN_COLLECTOR=0` for spool-only; run `portal-spool-scheduler --once` to drain.

Collector also registers device (`POST /api/v1/agent/register`) and caches `device_id` before Lane B handshake.

## Reverse-payload (POC)

1. Ingestion returns `reverse_payload_url` when `config/reverse_payloads.yaml` matches.
2. `GET /api/v1/reverse-payload-manifests/{id}` returns Ed25519-signed JSON.
3. Collector verifies with `REVERSE_PAYLOAD_ED25519_PUBLIC_KEY`, runs allowlisted commands.

**Future:** V8-isolated JS diagnostic scripts; compressed signed bundles; supply-chain controls in ADR 004.
