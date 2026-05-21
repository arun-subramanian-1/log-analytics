# Connector Hub — Jira Cloud (local POC)

Creates and tracks Jira Cloud issues for portal cases. **No webhooks** — outbound only.

## Dedup (no duplicate tickets)

Each issue is tagged with stable **labels**:

- `panw-portal`
- `portal-tenant-{tenant_id}`
- `portal-product-{product}`
- `portal-error-{error_id}` (sanitized)

Before create, the hub:

1. Checks **case-management** `external_tickets` for this `case_id`
2. **JQL search** for an issue with all four labels
3. Creates only if none exists

The issue **description** also includes `Portal case_id`, `Error ID`, and an **idempotency** hash for support visibility.

## Environment (Jira Cloud API token)

```bash
export JIRA_BASE_URL="https://YOUR-DOMAIN.atlassian.net"
export JIRA_EMAIL="you@example.com"
export JIRA_API_TOKEN="your-api-token"
export JIRA_PROJECT_KEY="EAR"          # default project
export JIRA_ISSUE_TYPE="Bug"
```

Product → project routing: `config/jira_routing.yaml` (override with `JIRA_ROUTING_PATH`).

## Run locally

```bash
# Terminal 1 — infra + apps (set JIRA_* in shell or .env)
export JIRA_BASE_URL=... JIRA_EMAIL=... JIRA_API_TOKEN=...
docker compose -f docker-compose.yml -f docker-compose.apps.yml up -d connector-hub ingestion case-management

# Terminal 2 — migrate external_tickets
cd services/case-management && alembic upgrade head

# Terminal 3 — connector-hub
cd services/connector-hub && PYTHONPATH=.:../../packages/shared-python/src \
  uvicorn app.main:app --port 8007
```

## API

`POST /internal/v1/tickets/ensure` (called by ingestion after `find-or-create-for-error`)

```json
{
  "case_id": "uuid",
  "product": "log-insights",
  "error_id": "DB_CONN.REFUSED.V1",
  "app_version": "1.5.0",
  "message": "optional"
}
```

Response: `{ "jira_key", "jira_url", "created", "linked" }`

Lane B ingest returns `jira_url` when Jira is configured.

## Design

Full ITSM design (OAuth, webhooks): [docs/architecture/07-itsm-connectors.md](../../docs/architecture/07-itsm-connectors.md)
