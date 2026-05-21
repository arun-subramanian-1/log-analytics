# C++ Enterprise Desktop Clients + Log Collector

Two desktop apps demonstrate **Lane A** (logs) and **Lane B** (`error_id`) via **`log_collector_lib`**. Collection runs in the spawned **`log-collector`** process (`src/internal/`).

| App | Product ID | Scenario |
|-----|------------|----------|
| **workspace-desktop** | `enterprise-workspace` | `LOG_INFO` + `REPORT_ERROR` |
| **insights-desktop** | `log-insights` | `REPORT_ERROR` (Lane B) |

## Architecture

```
Product app  →  log_collector_lib  →  log-collector (profile, capture, upload)
Server       →  case_id from error_id (not Jira/SF — see docs/architecture/15-case-id-vs-itsm-ids.md)
```

## Macros

```cpp
#include "log_collector_lib/macros.hpp"

LOG_INFO("AuthService", "session opened");
REPORT_ERROR("AUTH_TIMEOUT.LOGIN.V1", "Token validation timed out");
```

## Build

```bash
cd clients/cpp
cmake -B build -DPORTAL_BUILD_TESTS=ON
cmake --build build
```

Requires **libcurl** and **OpenSSL** for the `log-collector` binary.

## Run

Edit **`app.config.json`** next to each binary after build (same layout as `portal-collector-profile.json`):

```json
{
  "ingestion_url": "http://mac-studio.local:8001",
  "tenant_id": "default-tenant",
  "spawn_collector": true,
  "enable_spool": true,
  "os_log_last": "2m"
}
```

Search order: `PORTAL_APP_CONFIG` (optional path) → `<exe-dir>/app.config.json` → `~/Library/Application Support/PortalCollector/app.config.json` → `config/app.config.json`. Environment variables still override file values when set.

```bash
cd clients/cpp
cmake -B build -DPORTAL_BUILD_TESTS=ON
cmake --build build

# Lane A + B demo (LOG_INFO lines + AUTH_TIMEOUT error)
./build/workspace-desktop/workspace-desktop

# Lane B only (log-insights product)
./build/insights-desktop/insights-desktop
```

### What gets sent to the server

| Step | API | Payload |
|------|-----|---------|
| Lane B handshake | `POST /api/v1/errors` | `error_id`, severity, callsite, **ClientContext** (product, version, sku, **`device_id` from install profile**, …) |
| Supporting logs | `POST /api/v1/batches/upload` | `log_type=raw_text` — stack sample + **`--- portal_os_logs ---`** (macOS `log show` or sample file) |
| Fatal only | same upload | `log_type=crash_dump` artifact |

`device_id` is **installer-generated** and stored in `portal-collector-profile.json`. The collector reads it into `ClientContext` on every run — no bootstrap call required before the first error.

`POST /api/v1/agent/register` upserts fleet by **installer `device_id`** (from profile), refreshes hostname/os/last_seen. Same hostname may appear on multiple devices.

**Lane A:** `LOG_INFO` only buffers in-memory app log lines (stderr in dev). **No case** is created. On the next `REPORT_ERROR`, those lines are included in the `raw_text` batch under `--- portal_app_logs ---`.

**Lane B:** `REPORT_ERROR("AUTH_TIMEOUT.LOGIN.V1", …)` matches playbooks in the portal KB.

**User-reported (no exception):** `REPORT_USER_ISSUE("login_slow", "takes 8 seconds")` or `insights-desktop --report-issue=login_slow:…` — same Lane B pipeline with `error_id=user.reported.login_slow`; server returns a reverse-payload manifest for scoped log collection.

**OS logs in capture:** `log-collector` appends recent Unified Log lines (macOS) or `sample-os-logs-macos.txt` if `log show` is empty. Set `os_log_last` (e.g. `"5m"`) or `os_log_fixture` in `app.config.json`.

### Manual collector run (debug)

After a desktop app run, or with a hand-written trigger file:

```bash
# Ensure build/log-collector/app.config.json points at your ingestion URL
./build/log-collector/log-collector /tmp/portal-trigger-*.json
```

Drain offline spool:

```bash
./build/log-collector/portal-spool-scheduler --once
```

`portal-collector-profile.json`, `app.config.json`, `log-collector`, and `portal-spool-scheduler` are copied next to each app on build.

### Device identity

`device_id` is written into `portal-collector-profile.json` by the **installer** (UUID). The collector loads it via `ProfileLoader` and ships it on every request as `ClientContext.device_id`.

Legacy helper `device_registry.cpp` (cache + `POST /api/v1/agent/register`) remains in the tree for Rust agents and optional fleet-metadata upsert; the C++ collector **does not** call it on the Lane B path today.

### Spool + scheduler (offline / deferred upload)

Every `REPORT_ERROR` copies the trigger to the spool (default `~/Library/Caches/PortalCollector/spool`, or set `spool_dir` in `app.config.json`).

| `app.config.json` | Default | Meaning |
|-------------------|---------|---------|
| `spawn_collector` | `true` | `false` = spool only, no immediate fork |
| `enable_spool` | `true` | `false` disables spool copy |

Drain pending triggers:

```bash
./build/log-collector/portal-spool-scheduler --once
# or loop every 30s:
./build/log-collector/portal-spool-scheduler --interval 30
```

### Crash artifacts (POC)

`REPORT_FATAL` persists parent capture to spool `artifacts/crash-<error_instance_id>.txt` and uploads as `crash_dump` log type. Full Google Crashpad integration is future work.

## Reverse-payload (optional)

```bash
# Generate dev keys (prints hex for .env)
python3 -c "from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey; k=Ed25519PrivateKey.generate(); print('REVERSE_PAYLOAD_ED25519_PRIVATE_KEY='+k.private_bytes_raw().hex()); print('REVERSE_PAYLOAD_ED25519_PUBLIC_KEY='+k.public_key().public_bytes_raw().hex())"
```

Set `reverse_payload_ed25519_public_key` in `app.config.json` on the collector (and the private key on ingestion).
