from datetime import datetime

from portal_shared.models import NormalizedEvent

from app.worker import _build_signature, _index_name


def test_index_name_includes_tenant() -> None:
    assert "acme-corp" in _index_name("acme-corp")


def test_build_signature_hashes_primary_error() -> None:
    events = [
        NormalizedEvent(
            event_id="e1",
            batch_id="b1",
            case_id="c1",
            tenant_id="t1",
            timestamp=datetime.utcnow(),
            level="INFO",
            message="ok",
        ),
        NormalizedEvent(
            event_id="e2",
            batch_id="b1",
            case_id="c1",
            tenant_id="t1",
            timestamp=datetime.utcnow(),
            level="ERROR",
            message="connection timed out",
            error_code="AUTH_TIMEOUT",
            module="AuthService",
        ),
    ]
    sig = _build_signature(events)
    assert sig is not None
    assert sig.error_code == "AUTH_TIMEOUT"
    assert len(sig.signature_hash) == 16


def test_build_signature_returns_none_without_errors() -> None:
    events = [
        NormalizedEvent(
            event_id="e1",
            batch_id="b1",
            case_id="c1",
            tenant_id="t1",
            timestamp=datetime.utcnow(),
            level="INFO",
            message="ok",
        )
    ]
    assert _build_signature(events) is None
