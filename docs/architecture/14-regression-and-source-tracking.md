# Regression Linking & Source Tracking

[← Index](./00-index.md)

## Source URL

`source_url` is server-rendered at the time `POST /api/v1/errors` is handled, from three inputs:

| Input | Origin |
|-------|--------|
| `client_context.commit_sha` | Caller product binary's compile-time define, threaded via `log_collector_lib::init()` and the trigger file |
| `report.callsite.{file,line}` | Captured by `REPORT_ERROR(...)` macros (`__FILE__`, `__LINE__`) |
| URL template | `services/ingestion/config/source_url_templates.yaml`, matched on `(tenant_id, product)` — most-specific wins, with a default fallback |

Resolver: `app.throttling.resolve_source_url(tenant_id, product, commit_sha, callsite_file, callsite_line)`.

## Regression ticket linking (future)

When `error_id` is marked fixed in version X but recurs in >= X with fix deployed:

1. Version policy flags `regression`
2. Connector Hub creates **new** Jira issue
3. `issueLink` to previous ticket + `source_url` on both

**POC:** `jira_url` is `null`; design in [07-itsm-connectors.md](./07-itsm-connectors.md).
