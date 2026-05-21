# OpenTelemetry Compatibility Plan

[← Index](./00-index.md)

## Current state

| Component | Status |
|-----------|--------|
| OTel API + SDK | Installed |
| `setup_observability()` | All services call it |
| OTLP export | **Implemented** via `OTEL_EXPORTER_OTLP_ENDPOINT` |
| FastAPI auto-instrumentation | **`instrument_fastapi(app)`** on HTTP services |
| httpx propagation (BFF) | **Implemented** |
| Kafka consumer spans | Manual span in worker helper (optional) |
| Metrics | Phase 2 (Prometheus/OTLP metrics) |

---

## Architecture

```mermaid
flowchart LR
  subgraph services [Microservices]
    BFF[BFF]
    Ingest[Ingestion]
    Workers[Parser Correlation Resolution]
  end

  subgraph otel [OpenTelemetry SDK]
    Tracer[TracerProvider]
    OTLP[OTLP HTTP exporter]
  end

  subgraph backends [Backends]
    Tempo[Grafana Tempo]
    XRay[AWS X-Ray via ADOT]
    Jaeger[Jaeger]
  end

  BFF --> Tracer
  Ingest --> Tracer
  Workers --> Tracer
  Tracer --> OTLP
  OTLP --> Tempo
  OTLP --> XRay
  OTLP --> Jaeger
```

---

## Configuration (environment variables)

| Variable | Default | Purpose |
|----------|---------|---------|
| `OTEL_ENABLED` | `true` | Master switch |
| `OTEL_EXPORTER_OTLP_ENDPOINT` | none | e.g. `http://tempo:4318` |
| `OTEL_EXPORTER_OTLP_PROTOCOL` | `http/protobuf` | `http/protobuf` or `grpc` |
| `OTEL_SERVICE_NAME` | `SERVICE_NAME` env | Per-service name in traces |
| `OTEL_TRACES_EXPORTER` | `otlp` | `otlp`, `console`, `none` |
| `OTEL_RESOURCE_ATTRIBUTES` | — | `deployment.environment=prod` |

Legacy alias: `otel_exporter_endpoint` in Settings maps to OTLP endpoint.

---

## Implementation phases

### Phase 1 (done in repo)

- [x] OTLP span exporter when endpoint set; console fallback for local
- [x] `instrument_fastapi(app)` for all FastAPI services
- [x] `HTTPXClientInstrumentor` for BFF outbound calls
- [x] Structlog + resource attributes (`service.name`, `deployment.environment`)
- [x] Worker span helper `run_in_span(name, fn)`

### Phase 2 (recommended next)

- [ ] `opentelemetry-instrumentation-aiokafka` for consumers/producers
- [ ] `opentelemetry-instrumentation-sqlalchemy` on case-management
- [ ] `opentelemetry-instrumentation-boto3` for S3
- [ ] OTel Metrics: request latency, kafka lag, resolution hit rate
- [ ] Log correlation: inject `trace_id` / `span_id` into structlog context

### Phase 3 (EKS production)

- [ ] ADOT collector DaemonSet or sidecar
- [ ] Export to **Amazon Managed Prometheus** + **X-Ray**
- [ ] Sampling: parent-based, 10% on health checks, 100% on errors

---

## Service instrumentation map

| Service | HTTP traces | Worker spans | Notes |
|---------|-------------|--------------|-------|
| bff | FastAPI + httpx | — | Propagates to downstream |
| ingestion | FastAPI | — | |
| case-management | FastAPI | — | + SQLAlchemy in Phase 2 |
| knowledge-base | FastAPI | — | |
| resolution | FastAPI | Kafka handler span | |
| diagnostic | FastAPI | Kafka handler span | |
| notification | FastAPI | — | |
| auth-adapter | FastAPI | — | |
| parser | — | Kafka handler span | |
| correlation | — | Kafka handler span | |

---

## Local dev with Tempo

```bash
docker run -d --name tempo -p 4318:4318 grafana/tempo:latest \
  -config.file=/etc/tempo.yaml
export OTEL_EXPORTER_OTLP_ENDPOINT=http://localhost:4318
export OTEL_TRACES_EXPORTER=otlp
```

Or console-only:

```bash
export OTEL_TRACES_EXPORTER=console
```

---

## Code entry points

- [`packages/shared-python/src/portal_shared/observability.py`](../../packages/shared-python/src/portal_shared/observability.py)
- [`packages/shared-python/src/portal_shared/config.py`](../../packages/shared-python/src/portal_shared/config.py)
