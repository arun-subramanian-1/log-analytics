from datetime import datetime

from portal_shared.models import CollectionManifest, EvidenceItem, EvidenceType, NormalizedEvent


def test_normalized_event_schema():
    event = NormalizedEvent(
        event_id="e1",
        batch_id="b1",
        case_id="c1",
        tenant_id="t1",
        timestamp=datetime.utcnow(),
        level="ERROR",
        message="Connection timed out",
        error_code="AUTH_TIMEOUT",
    )
    assert event.error_code == "AUTH_TIMEOUT"


def test_collection_manifest():
    manifest = CollectionManifest(
        request_id="r1",
        case_id="c1",
        tenant_id="t1",
        device_id="d1",
        items=[
            EvidenceItem(
                type=EvidenceType.FILE,
                path_glob="%ProgramData%/App/config.xml",
                reason="Config required",
            )
        ],
        customer_message="Please allow collection",
    )
    assert len(manifest.items) == 1
