# Install profile and case_id

## case_id (server-side)

A **support case** groups logs, correlation, and ITSM for one `error_id` bucket.

| Who | Responsibility |
|-----|----------------|
| **Client** | Sends stable `error_id` + per-occurrence `error_instance_id` |
| **Server** | `POST /api/v1/cases/find-or-create-for-error` → `case_id` |

The client **never** sends `case_id`. Do not put case UUIDs in install profile JSON.

## Install profile (JSON)

Loaded by the `log-collector` process at startup. Carries the install-level
identity (tenant, license, OS, …).

**File:** `portal-collector-profile.json` (shipped next to `log-collector` binary)

```json
{
  "product_id": "enterprise-workspace",
  "version": "1.4.2",
  "build_number": "4821",
  "sku": "enterprise",
  "license_id": "LIC-TEST",
  "install_id": "install-test",
  "device_id": "11111111-2222-3333-4444-555555555555",
  "os": "macos",
  "os_version": "14.0",
  "layout": "desktop",
  "release_channel": "stable",
  "environment": "prod",
  "agent_version": "0.2.0"
}
```

Per-build product identity is supplied separately by the product app — see
[Product app integration](#product-app-integration) below.

| Field | Source | Travels via |
|-------|--------|-------------|
| `device_id` | Installer-generated UUID in profile JSON | `ClientContext.device_id` on every Lane B / batch upload |
| `commit_sha`, `build_hash`, caller `product_id`, caller `version` | Product app's `target_compile_definitions PORTAL_PRODUCT_*` + `log_collector_lib::init(ProductIdentity{...})` | Trigger file `caller_*` fields |
| `source_url_template` | `services/ingestion/config/source_url_templates.yaml` (per tenant + product) | Server renders `source_url` in the `POST /api/v1/errors` response |

## Load order (`ProfileLoader`)

1. `PORTAL_COLLECTOR_PROFILE` env
2. `<exe-dir>/portal-collector-profile.json`
3. macOS: `~/Library/Application Support/PortalCollector/...`
4. Windows: `%ProgramData%\PortalCollector\...`

## Product app integration

```cpp
#include "log_collector_lib/launcher.hpp"
#include "log_collector_lib/macros.hpp"

int main() {
  // Per-build identity baked in by CMake target_compile_definitions —
  // travels in the trigger file so the collector knows the caller's SHA.
  log_collector_lib::init({PORTAL_PRODUCT_ID, PORTAL_PRODUCT_VERSION,
                          PORTAL_PRODUCT_COMMIT_SHA, PORTAL_PRODUCT_BUILD_HASH});
  REPORT_ERROR("AUTH_TIMEOUT.LOGIN.V1", "Token validation timed out");
  // User clicked "Report a problem" — no exception required:
  REPORT_USER_ISSUE("login_slow", "Login takes more than 5 seconds");
}
```

CMake passes the values in:

```cmake
target_compile_definitions(workspace-desktop PRIVATE
  PORTAL_PRODUCT_ID="workspace-desktop"
  PORTAL_PRODUCT_VERSION="${WORKSPACE_DESKTOP_VERSION}"
  PORTAL_PRODUCT_COMMIT_SHA="${WORKSPACE_DESKTOP_COMMIT_SHA}"
  PORTAL_PRODUCT_BUILD_HASH="${WORKSPACE_DESKTOP_BUILD_HASH}"
)
```

No profile loading, no `CollectorRuntime`, no curl in the product binary.

## CMake

Post-build copies `log-collector` + profile JSON next to `workspace-desktop` / `insights-desktop`.
