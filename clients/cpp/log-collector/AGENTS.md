# log-collector (standalone process)

Executable only — not linked by product apps.

## Layout

```
log-collector/
  main.cpp
  src/internal/          # implementation
  include/log_collector/internal/
  config/portal-collector-profile.json
```

## Responsibilities

- Read trigger file (`argv[1]`)
- Load install profile (`ProfileLoader`)
- Parent capture, `POST /api/v1/errors`, optional reverse-payload (Ed25519)
- Upload attachments when `throttle.decision == collect`

Product apps use **`log_collector_lib`** in `../log-collector-lib/`.

## Binaries

| Binary | Role |
|--------|------|
| `log-collector` | Profile, device register, Lane B handshake, upload, reverse-payload |
| `portal-spool-scheduler` | Drain `*.pending` triggers from spool |

## Tests

Changes under `src/internal/` require updates in `tests/` and `ctest` pass (repo **95%** coverage gate — see root `CLAUDE.md`).
