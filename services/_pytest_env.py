"""Imported by service tests/conftest.py to align env when pytest rootdir is a service folder."""

import os

os.environ.setdefault("OTEL_ENABLED", "false")
os.environ.setdefault("OTEL_TRACES_EXPORTER", "none")
os.environ.setdefault("OTEL_EXPORTER_OTLP_ENDPOINT", "")
