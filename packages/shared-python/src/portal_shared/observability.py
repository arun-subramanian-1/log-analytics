import logging
import os
from typing import Any, Callable, Optional, TypeVar

import structlog
from opentelemetry import trace
from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor, ConsoleSpanExporter

from portal_shared.config import Settings

_tracer: Optional[trace.Tracer] = None
_httpx_instrumented = False
_fastapi_apps: set[int] = set()


def _build_resource(settings: Settings) -> Resource:
    attrs = {
        "service.name": settings.resolved_otel_service_name,
        "deployment.environment": settings.environment,
    }
    extra = os.getenv("OTEL_RESOURCE_ATTRIBUTES", "")
    for part in extra.split(","):
        part = part.strip()
        if "=" in part:
            k, v = part.split("=", 1)
            attrs[k.strip()] = v.strip()
    return Resource.create(attrs)


def _create_span_exporter(settings: Settings):
    exporter_type = settings.otel_traces_exporter.lower()
    if exporter_type == "none":
        return None
    if exporter_type == "console":
        return ConsoleSpanExporter()
    if not settings.otel_exporter_endpoint:
        return None
    return OTLPSpanExporter(endpoint=f"{settings.otel_exporter_endpoint.rstrip('/')}/v1/traces")


def setup_observability(settings: Settings) -> trace.Tracer:
    global _tracer
    structlog.configure(
        processors=[
            structlog.processors.add_log_level,
            structlog.processors.TimeStamper(fmt="iso"),
            structlog.processors.JSONRenderer(),
        ],
        wrapper_class=structlog.make_filtering_bound_logger(
            logging.getLevelName(settings.log_level)
        ),
    )

    if not settings.otel_enabled:
        _tracer = trace.get_tracer(settings.resolved_otel_service_name)
        return _tracer

    resource = _build_resource(settings)
    provider = TracerProvider(resource=resource)
    exporter = _create_span_exporter(settings)
    if exporter is not None:
        provider.add_span_processor(BatchSpanProcessor(exporter))
    trace.set_tracer_provider(provider)
    _tracer = trace.get_tracer(settings.resolved_otel_service_name)
    return _tracer


def instrument_httpx() -> None:
    global _httpx_instrumented
    if not _httpx_instrumented:
        from opentelemetry.instrumentation.httpx import HTTPXClientInstrumentor

        HTTPXClientInstrumentor().instrument()
        _httpx_instrumented = True


def instrument_fastapi(app: Any, settings: Optional[Settings] = None) -> None:
    """Auto-instrument FastAPI for HTTP server spans (W3C trace context)."""
    if settings is None:
        from portal_shared.config import get_settings

        settings = get_settings()
    if not settings.otel_enabled:
        return
    app_id = id(app)
    if app_id in _fastapi_apps:
        return
    from opentelemetry.instrumentation.fastapi import FastAPIInstrumentor

    FastAPIInstrumentor.instrument_app(app, excluded_urls="health,.*health.*")
    _fastapi_apps.add(app_id)


def get_tracer() -> trace.Tracer:
    if _tracer is None:
        return trace.get_tracer("portal")
    return _tracer


T = TypeVar("T")


async def run_in_span_async(
    name: str,
    coro_fn: Callable[[], Any],
    attributes: Optional[dict[str, Any]] = None,
) -> Any:
    """Run an async callable inside a span (Kafka workers)."""
    tracer = get_tracer()
    with tracer.start_as_current_span(name) as span:
        if attributes:
            for k, v in attributes.items():
                span.set_attribute(k, str(v))
        return await coro_fn()


def run_in_span(
    name: str,
    fn: Callable[[], T],
    attributes: Optional[dict[str, Any]] = None,
) -> T:
    """Run a sync callable inside a span."""
    tracer = get_tracer()
    with tracer.start_as_current_span(name) as span:
        if attributes:
            for k, v in attributes.items():
                span.set_attribute(k, str(v))
        return fn()
