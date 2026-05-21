from app.parsers.registry import ParserRegistry, default_registry

# Back-compat alias used by older tests
PARSERS = default_registry()._strategies

__all__ = ["ParserRegistry", "default_registry", "PARSERS"]
