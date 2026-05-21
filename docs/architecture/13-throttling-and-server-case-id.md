# Throttling & Server-Generated case_id

[← Index](./00-index.md)

## case_id

- Client sends `error_id` + `error_instance_id` only.
- `POST /api/v1/cases/find-or-create-for-error` returns stable `case_id` per `(tenant, product, error_id)`.
- Mapping table: `error_case_mappings`.

## Throttling

Rules in `services/ingestion/config/throttling.yaml`. First match wins.

Redis key: `throttle:{tenant}:{product}:{version}:{error_id}:{hour_bucket}`

| Decision | Behavior |
|----------|----------|
| `collect` | Full `ClientErrorDeclaredEvent` + attachments |
| `count_only` | `ClientErrorCountedEvent`; skip body persist |

Response field: `throttle.decision`, `throttle.reason`, `throttle.retry_after_s`.

## Overrides

Per `product`, `version` (fnmatch / `>=`), `error_id` — see YAML examples.
