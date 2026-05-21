---
name: cpp-log-collector
description: >-
  Guides C++ log_collector_lib + log-collector process layout. Use when editing
  clients/cpp/log-collector-lib, clients/cpp/log-collector, workspace-desktop,
  insights-desktop, REPORT_ERROR macros, or trigger files.
disable-model-invocation: true
---

# C++ Log Collector

## Layout

| Piece | Path |
|-------|------|
| Product lib | `log-collector-lib/` — `log_collector_lib` namespace, macros |
| Process | `log-collector/` executable — `src/internal/`, `include/log_collector/internal/` |
| Apps | Link **only** `log_collector_lib` |

## Macros

```cpp
#include "log_collector_lib/macros.hpp"
REPORT_ERROR("AUTH_TIMEOUT.LOGIN.V1", "message");
LOG_INFO("Module", "message");
```

## Reverse payload (collector)

- Ingestion may return `reverse_payload_url`
- Collector fetches manifest, **Ed25519 verify** (`REVERSE_PAYLOAD_ED25519_PUBLIC_KEY`)
- Allowlisted commands only (POC)

## Doc sync

If you change spawn contract, profile loading, or ingest handshake → update `docs/architecture/12-client-process-model.md` and `CLAUDE.md`.

## Tests (required on change)

Edits under `log-collector-lib/`, `log-collector/src/internal/`, or product apps must add/update tests in that target’s `tests/` and run `ctest` (repo gate **95%** with coverage enabled in `./scripts/test-all.sh`).

## Build

```bash
cd clients/cpp && cmake -B build -DPORTAL_BUILD_TESTS=ON && cmake --build build && ctest
```
