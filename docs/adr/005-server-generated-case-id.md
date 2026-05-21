# ADR 005: Server-generated case_id

## Status

Accepted

## Context

`poc_support_case_id` in client JSON was incorrect — cases are portal tickets, not install metadata.

## Decision

- Client sends `error_id` + `error_instance_id`.
- Server `find-or-create-for-error` on `(tenant, product, error_id)`.
- Ingestion rejects `case_id` in request body (`extra=forbid`).

## Consequences

- Demos no longer need pre-seeded case UUIDs in profile JSON.
- Host apps do not call `set_support_case_id()` for error lane B.
