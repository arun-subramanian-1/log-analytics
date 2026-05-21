---
description: Non-negotiable architecture invariants for log collector and ingestion
alwaysApply: true
---

# Architecture invariants

1. **`log_collector_lib`** (`clients/cpp/log-collector-lib/`) — lightweight product library; spawn + macros today. No profile/HTTP in product apps.
2. **`log-collector` executable** — `src/internal/` holds collector implementation; only this process loads install profile.
3. **Lane B** — no client `case_id`; server `find-or-create-for-error`. Jira/SF keys are async via Connector Hub ([15-case-id-vs-itsm-ids.md](docs/architecture/15-case-id-vs-itsm-ids.md)).
4. **Throttling** on every `POST /api/v1/errors`.
5. **Doc sync** — code changes that affect design must update `docs/architecture/`, ADRs, relevant `.cursor/skills/`, **and the interview presentation `presentations/system-design.html`** in the same change. See [03-presentation-sync.md](./03-presentation-sync.md). Edits to the deck that change a claim must also flow back into the architecture markdown.
6. **Test sync** — source changes must include unit tests and pass the **95%** coverage gate (`01-tests-on-source-change.md`).
7. **No direct S3/Kafka/Postgres from C++ collector** — only HTTP to ingestion. Enforced by `scripts/guards/no-direct-s3-in-cpp.sh`.
8. **Caller `commit_sha` lives on the calling product binary** — not in the collector install profile. Threaded via `log_collector_lib::init(ProductIdentity)` → trigger file `caller_*` fields.
9. **`source_url_template` is server-side per (tenant, product)** — `services/ingestion/config/source_url_templates.yaml`. Never ship the template to clients.

Do not reintroduce `poc_support_case_id` or `log-collector-launcher` naming (renamed to `log-collector-lib`).
