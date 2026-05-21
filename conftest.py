"""Root pytest: shared package on PYTHONPATH only (each service test sets its own `app` path)."""

from pathlib import Path
import os
import sys

# Disable OpenTelemetry during unit tests (avoids "I/O operation on closed file" on shutdown).
os.environ.setdefault("OTEL_ENABLED", "false")
os.environ.setdefault("OTEL_TRACES_EXPORTER", "none")
os.environ.setdefault("OTEL_EXPORTER_OTLP_ENDPOINT", "")

ROOT = Path(__file__).resolve().parent
SHARED = ROOT / "packages" / "shared-python" / "src"
if str(SHARED) not in sys.path:
    sys.path.insert(0, str(SHARED))
