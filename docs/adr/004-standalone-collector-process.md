# ADR 004: Standalone log-collector process

## Status

Accepted

## Context

Product apps embedded collector logic and read install profile JSON, coupling apps to ingestion internals.

## Decision

- Lightweight **`log_collector_lib`** for product apps (spawn + macros today).
- **`log-collector`** executable owns profile, capture, upload (`src/internal/`).
- Trigger file IPC; one spawn per report (POC).

## Implemented (POC)

| Item | Notes |
|------|--------|
| Temp-dir spool | `PORTAL_SPOOL_DIR`; lib copies `.pending` triggers |
| Scheduled uploader | `portal-spool-scheduler` drains spool → `log-collector` |
| Device identity | Installer `device_id` in profile → `ClientContext`; optional `device_registry.cpp` for agent metadata upsert |
| Crash artifact | `persist_crash_artifact()`; full Crashpad later |

## Future

| Item | Notes |
|------|--------|
| Google Crashpad/Breakpad | Replace in-process capture POC |
| V8 reverse-payload | Replace allowlisted shell POC |
| Windows spawn + MiniDump | `log_collector_lib` on Windows |

## Consequences

- Product rebuilds do not need curl/profile code in-app.
- `log_collector_internal` is not linked from product binaries.
