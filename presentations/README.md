# Presentations

## Interview system design deck

**File:** [system-design.html](./system-design.html)

Covers the [problem statement](../problem-statement.txt): architecture, dual ingest, parsing, correlation, resolution, version policy, smart diagnostics, reverse-payload, ITSM, storage, use cases, and repo implementation status.

**Sync rule:** ITSM + “how does the user know it’s fixed?” canonical truth is [`docs/architecture/07-itsm-connectors.md` § Repository POC](../docs/architecture/07-itsm-connectors.md#repository-poc--who-sees-what-canonical). When editing this deck or `interview-answer.md` / `20-textbook-narrative.md`, update that section first (or in the same PR). See `.cursor/rules/03-presentation-sync.md`.

### View

```bash
open presentations/system-design.html
```

Or drag the file into any browser. **Requires network on first load** for Mermaid + Google Fonts (CDN).

### Design

- **Theme:** Soft slate background, Fraunces + DM Sans typography, blue/teal/orange accents
- **Diagrams:** [Mermaid](https://mermaid.js.org) flowcharts & sequence diagrams (aligned with `docs/architecture/`)
- **Layout:** Full-viewport slides; diagrams scale in centered panels

### Controls

| Action | Keys / UI |
|--------|------|
| Next slide | `→`, `Space`, **Next** button, swipe left |
| Previous slide | `←`, **Prev** button, swipe right |
| First slide | `Home` key, **Home** button |
| Last slide | `End` key, **End** button |
| Fullscreen | `F` |

Progress bar and slide counter are at the bottom. Deep links: `#1` … `#21`.
