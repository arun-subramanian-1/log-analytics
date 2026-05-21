# Multi-Format Log Parsing

[← Index](./00-index.md)

All formats converge to **NormalizedEvent** before correlation. Parsing is pluggable per `log_type`; correlation never branches on OS.

---

## Parser routing

```mermaid
flowchart LR
  Batch[LogBatchReceived] --> Router{log_type?}
  Router -->|raw_text| RawP[RawTextParser]
  Router -->|windows_event| WinP[WindowsEventParser]
  Router -->|macos_unified| MacP[macOSUnifiedParser]

  RawP --> Norm[NormalizedEvent]
  WinP --> Norm
  MacP --> Norm

  Norm --> Out[Kafka log.batch.parsed]
```

Implementation: [`services/parser/app/parsers/`](../../services/parser/app/parsers/).

---

## Raw application logs (Windows and macOS)

Sources: `app.log`, installer logs, crash dump text, stderr.

```mermaid
sequenceDiagram
  participant File as RawLogFile
  participant Parser as RawTextParser
  participant Norm as NormalizedEvent

  File->>Parser: Line-oriented stream
  Note over Parser: Timestamp regex, level keywords
  Note over Parser: error_code= MODULE= extraction
  Note over Parser: Multiline stack stitch
  Parser->>Norm: event_id, level, message, module, source_file:line
```

| Signal | Extraction |
|--------|------------|
| `2024-01-15T10:00:05Z ERROR` | `timestamp`, `level` |
| `error_code=AUTH_TIMEOUT` | `error_code` |
| `module=AuthService` | `component` / `module` |
| `at … (TokenValidator.java:142)` | `source_file`, `source_line` |

---

## Windows Event Log

Agent exports **EVTX → JSONL** (or server-side `python-evtx`).

| Windows field | NormalizedEvent |
|---------------|-----------------|
| `EventID` | `error_code` |
| `ProviderName` | `component` |
| `Level` | `level` |
| `Message` | `message` |
| `TimeCreated` | `timestamp` |
| Full record | `structured_fields` |

---

## macOS Unified Logging

Equivalent to Windows Event Log via **Unified Logging** (`log show --style json`).

| macOS field | NormalizedEvent |
|-------------|-----------------|
| `subsystem` | `component` |
| `messageType` | `level` |
| `eventMessage` | `message` |
| `timestamp` | `timestamp` |

**Parity:**

| Concern | Windows | macOS |
|---------|---------|-------|
| System API | Event Log (EVTX) | Unified Logging |
| Export | Agent JSONL | `log show`, oslog JSON |
| Correlation ID | ActivityId | `trace_id` in structured_fields |

---

## Canonical schema

```mermaid
erDiagram
  NormalizedEvent {
    string event_id PK
    string batch_id
    string case_id
    string tenant_id
    datetime timestamp
    string level
    string component
    string message
    string error_code
    string module
    string source_file
    int source_line
    json structured_fields
    string raw_pointer
  }
```

---

## Lane B attachments

Supporting logs uploaded with `POST /api/v1/errors/{id}/attachments` use the same parsers. Parsed events are tagged with parent `error_id` and linked to the error report timeline in OpenSearch.

---

## Next

- [05-correlation.md](./05-correlation.md) — pattern detection on NormalizedEvents
