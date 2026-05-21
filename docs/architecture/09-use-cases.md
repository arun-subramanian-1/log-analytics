# End-to-End Use Cases

[← Index](./00-index.md)

---

## UC-1 — Known issue on Windows (Lane A, fast resolution)

```mermaid
sequenceDiagram
  actor Support
  participant Portal
  participant Ingest
  participant Parser
  participant Corr
  participant Res
  participant KB
  participant User as Customer

  Support->>Portal: Upload EVTX JSONL + case + ClientContext
  Portal->>Ingest: POST batch
  Ingest->>Parser: Kafka log.batch.received
  Parser->>Corr: NormalizedEvents
  Corr->>KB: Source map + signature AUTH_TIMEOUT
  Corr->>Res: log.correlated
  Res->>KB: Match playbook
  Res->>Portal: resolution_matched
  Portal->>User: Fix card
```

---

## UC-2 — Unknown pattern → new issue → Jira

```mermaid
sequenceDiagram
  participant Corr
  participant Res
  participant Diag
  participant KB
  participant Hub as ConnectorHub
  participant Jira

  Corr->>Res: new signature no label
  Res->>Diag: low confidence
  Diag->>KB: RAG + evidence templates
  Diag->>Hub: propose issue draft
  Note over Hub: KB admin approves
  Hub->>Jira: PROJ-5678
  KB->>KB: Promote to ISSUE-NEW-42
```

---

## UC-3 — macOS + Windows same issue (Lane A)

```mermaid
flowchart TB
  MacBatch[macOS unified log] --> ParserM[macOS Parser]
  WinBatch[Windows event log] --> ParserW[Windows Parser]
  ParserM --> NE[NormalizedEvent]
  ParserW --> NE
  NE --> Corr[Correlation]
  Corr --> Sig[Same signature_hash]
  Sig --> Issue[ISSUE-1042]
```

---

## UC-4 — Version 1.4 actionable, 1.5 regression

```mermaid
sequenceDiagram
  participant Agent
  participant Corr
  participant Ver as VersionPolicy
  participant Res
  participant Hub
  participant Jira

  Agent->>Corr: v1.4.2 AUTH_TIMEOUT + ClientContext
  Corr->>Res: correlated
  Res->>Ver: actionable
  Res->>Hub: comment SUP-100

  Agent->>Corr: v1.5.0 same bucket fix deployed
  Corr->>Res: correlated
  Res->>Ver: regression
  Res->>Hub: create SUP-101 linked P1
```

---

## UC-5 — Lane B: client error_id → instant resolution (NEW)

```mermaid
sequenceDiagram
  participant SDK as Desktop SDK
  participant Ingest
  participant Corr
  participant KB
  participant Res
  participant Hub
  participant Jira
  participant Portal

  SDK->>Ingest: POST /errors error_id=AUTH.TOKEN.EXPIRED + context
  SDK->>Ingest: POST attachments app.log
  Ingest->>Corr: client.error.received
  Corr->>KB: error_id maps ISSUE-1042
  Corr->>Res: skip signature hash confidence=1.0
  Res->>Portal: playbook immediately
  Res->>Hub: add Jira comment with sku license_id
  Note over Hub,Jira: Single hop no diagnostic
```

**Talking point:** Engineering owns `error_id`; support gets deterministic routing.

---

## UC-6 — Lane A + Lane B merge on same case (NEW)

```mermaid
sequenceDiagram
  participant Agent
  participant SDK
  participant Corr
  participant KB
  participant Hub

  Agent->>Corr: Logs derive signature_hash X
  SDK->>Corr: error_id maps ISSUE-1042
  Corr->>KB: Link X to ISSUE-1042
  Note over Corr: Higher confidence merged occurrence
  Corr->>Hub: One Jira ticket PROJ-100
  Note over Hub: No duplicate tickets
```

---

## UC-7 — SKU-scoped suppression (NEW)

```mermaid
flowchart TB
  Occ[Occurrence ISSUE-BETA-UI] --> Policy{sku_scope check}
  Policy -->|client sku=enterprise| Show[Show playbook]
  Policy -->|client sku=pro| Suppress[Suppress customer alert]
  Suppress --> Count[Internal count only]
  Show --> ITSM[Jira enterprise queue]
```

Issue `ISSUE-BETA-UI` has `sku_scope: ["enterprise"]` and `release_channel: ["beta"]`. Pro SKU customers on stable channel: occurrence logged, no customer-facing resolution card.

---

## UC-8 — ITSM inbound: Jira Done closes portal case

```mermaid
sequenceDiagram
  participant Engineer
  participant Jira
  participant Hub
  participant CM as CaseManagement

  Engineer->>Jira: Transition Done
  Jira->>Hub: webhook issue_updated
  Hub->>CM: case status=closed
  Hub->>CM: audit sync_from_jira
```

---

## Next

- [07-itsm-connectors.md](./07-itsm-connectors.md)
- [10-observability-and-metrics.md](./10-observability-and-metrics.md)
