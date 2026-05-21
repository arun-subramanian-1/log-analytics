---
name: server-ingestion-contract
description: >-
  Server error ingest: server case_id, throttling, reverse_payload_url, Ed25519 manifests.
  Use when editing services/ingestion, case-management, portal_shared models.
disable-model-invocation: true
---

# Server ingestion contract

## POST /api/v1/errors

No client `case_id`. Response includes `reverse_payload_url` when configured in `config/reverse_payloads.yaml`.

## Reverse payload

- `GET /api/v1/reverse-payload-manifests/{manifest_id}` — Ed25519-signed JSON
- Env: `REVERSE_PAYLOAD_ED25519_PRIVATE_KEY` (ingestion), `REVERSE_PAYLOAD_ED25519_PUBLIC_KEY` (collector)

## Portal case_id vs ITSM

Portal `case_id` is server UUID from `error_id`. Jira/SF ids come later from Connector Hub — see `docs/architecture/15-case-id-vs-itsm-ids.md`.

## Tests (required on change)

Any edit under `services/ingestion/app/` must include matching tests under `services/ingestion/tests/` and pass:

```bash
cd services/ingestion && PYTHONPATH=.:../../packages/shared-python/src pytest --cov=app --cov-fail-under=95 -q
```

## Doc sync

API or throttle rule changes → update `docs/architecture/02`, `13`, `14-proxy-gateway-ingestion.md`, and this skill.
