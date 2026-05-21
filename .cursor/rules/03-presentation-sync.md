---
description: Keep presentations/system-design.html in sync with code + design docs (bidirectional)
alwaysApply: true
---

# Presentation ↔ design ↔ code sync (required)

`presentations/system-design.html` is the **running interview deck** for this system. It is treated as a first-class design artefact, not as marketing. It must stay accurate.

## The rule (bidirectional)

| Trigger | Required follow-up in same change |
|---------|----------------------------------|
| Code change affecting design (API contract, data model, client/server boundary, security posture, ingestion pipeline, ITSM model, version policy, KB structure) | Update `presentations/system-design.html` **and** the relevant `docs/architecture/*.md` |
| Edit to a `docs/architecture/*.md` ADR, or to `PLAN.md` status that crosses a design boundary | Update `presentations/system-design.html` to match |
| Edit to `presentations/system-design.html` content (not styling) | Verify the matching `docs/architecture/*.md` and `PLAN.md` row reflect the same claim |
| ITSM, Jira, “is it fixed?”, analyst vs end-user notification | **Single source:** [07-itsm-connectors.md § Repository POC](../docs/architecture/07-itsm-connectors.md#repository-poc--who-sees-what-canonical) — update there first; link from deck / `interview-answer.md` / `20-textbook-narrative.md` instead of duplicating tables |

## What counts as "affecting design"

Anything that could change the answer to an interview question. Examples that **do** require a deck update:

- Endpoints, request/response shape, headers
- Trigger file fields, install-profile fields, client-side vs server-side ownership
- Storage topology, retention, tenant isolation
- Security boundary (what the client may / may not access — S3, Kafka, Postgres, keys)
- New architectural invariants in `CLAUDE.md`
- Resolution tiers, confidence thresholds, throttle semantics

Examples that **do not** require a deck update: formatting, internal renames, comments, log message text, test additions that don't change behaviour.

## How to update the deck

The deck is plain HTML with inline Mermaid in `<pre class="mermaid">`. Edits are usually:

1. Patch a Mermaid sequence/flow diagram (search the slide by `data-title=`).
2. Patch the callouts (`<div class="callout">`) or guardrail pills (`<div class="pills">`).
3. Touch the "Implemented capabilities" or "What we borrowed & what's novel" slides when the capability list changes.

Do **not** silently delete a slide that documents a previous design — re-author it to reflect the new design with the same talking-point coverage.

## Verification before claiming done

- The deck still renders (Mermaid is valid; no broken `<pre>` blocks).
- The slide that touches the changed area shows the **new** behaviour.
- The matching `docs/architecture/*.md` and `PLAN.md` row reference the same change.
- If the change introduces or removes an invariant, `CLAUDE.md` is also updated.

## Common slips to avoid

- Changing `ClientContext`, `InstallProfile`, trigger file, or any ingestion endpoint without checking the **Client model** and **Architecture** slides.
- Adding a new microservice without adding it to the **Storage topology** and **Architecture** flowcharts.
- Removing a capability without striking the matching bullet in **Implemented capabilities** / **What we borrowed & novel**.
- Touching the deck but forgetting `docs/architecture/` — the deck must never disagree with the architecture markdown.
