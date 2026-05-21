"""Load a service `app` package without clashing with other services named `app`."""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[2]

_SERVICE_PATHS = [
    REPO_ROOT / "services" / name
    for name in (
        "parser",
        "ingestion",
        "case-management",
        "knowledge-base",
        "auth-adapter",
        "notification",
        "diagnostic",
        "resolution",
        "correlation",
    )
] + [REPO_ROOT / "apps" / "bff"]


def _purge_app_modules() -> None:
    for key in list(sys.modules.keys()):
        if key == "app" or key.startswith("app."):
            del sys.modules[key]


def import_service_module(service_dir: Path, module: str) -> Any:
    """Import a module from a single service directory (isolates the `app` package)."""
    _purge_app_modules()
    for p in _SERVICE_PATHS:
        s = str(p)
        while s in sys.path:
            sys.path.remove(s)
    sys.path.insert(0, str(service_dir))
    return __import__(module, fromlist=["__name__"])


def import_app(service_dir: Path, module: str = "app.main") -> Any:
    """Import FastAPI `app` from exactly one service directory."""
    return import_service_module(service_dir, module).app
