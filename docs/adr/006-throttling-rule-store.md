# ADR 006: Throttling rule store

## Status

Accepted

## Context

Unbounded error ingest would overwhelm storage and correlation for hot `error_id` buckets.

## Decision

- YAML rules loaded at ingestion startup.
- Redis hourly counters per `(tenant, product, version, error_id)`.
- Return `collect` or `count_only` to client; emit `client.error.counted` when throttled.

## Consequences

- Client collector skips attachment upload when `count_only`.
- Overrides per product/version/error_id without client changes.
