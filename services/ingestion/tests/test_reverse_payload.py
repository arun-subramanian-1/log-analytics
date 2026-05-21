import os
from pathlib import Path

import pytest
import yaml
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from app.reverse_payload_registry import (
    ReversePayloadRule,
    load_rules,
    resolve_reverse_payload_url,
    select_manifest_id,
)
from app.reverse_payload_signing import (
    load_manifest_commands,
    public_key_hex,
    sign_manifest_payload,
)
from portal_shared.config import get_settings


def test_resolve_reverse_payload_url_for_insights_error() -> None:
    settings = get_settings()
    url = resolve_reverse_payload_url(
        settings, product="log-insights", error_id="DB_CONN.REFUSED.V1"
    )
    assert url is not None
    assert "db-conn-refused-v1" in url


def test_sign_manifest_roundtrip() -> None:
    private_key = Ed25519PrivateKey.generate()
    os.environ["REVERSE_PAYLOAD_ED25519_PRIVATE_KEY"] = private_key.private_bytes_raw().hex()
    signed = sign_manifest_payload(["uname -a"])
    assert signed is not None
    assert signed["algorithm"] == "ed25519"
    assert "signature" in signed
    assert "signed_payload" in signed


def test_sign_manifest_without_private_key() -> None:
    os.environ.pop("REVERSE_PAYLOAD_ED25519_PRIVATE_KEY", None)
    assert sign_manifest_payload(["echo"]) is None


def test_sign_manifest_rejects_invalid_private_key_hex() -> None:
    os.environ["REVERSE_PAYLOAD_ED25519_PRIVATE_KEY"] = "not-hex"
    assert sign_manifest_payload(["echo"]) is None


def test_public_key_hex_from_private_key() -> None:
    private_key = Ed25519PrivateKey.generate()
    os.environ["REVERSE_PAYLOAD_ED25519_PRIVATE_KEY"] = private_key.private_bytes_raw().hex()
    os.environ.pop("REVERSE_PAYLOAD_ED25519_PUBLIC_KEY", None)
    pk = public_key_hex()
    assert pk is not None
    assert len(pk) == 64


def test_public_key_hex_from_env_when_no_private_key() -> None:
    os.environ.pop("REVERSE_PAYLOAD_ED25519_PRIVATE_KEY", None)
    os.environ["REVERSE_PAYLOAD_ED25519_PUBLIC_KEY"] = "aa" * 32
    assert public_key_hex() == "aa" * 32


def test_load_manifest_commands_from_file(tmp_path: Path) -> None:
    manifest_path = tmp_path / "manifests.yaml"
    manifest_path.write_text(yaml.dump({"demo-manifest": ["uname -a"]}))
    os.environ["REVERSE_PAYLOAD_MANIFESTS_PATH"] = str(manifest_path)
    assert load_manifest_commands("demo-manifest") == ["uname -a"]
    assert load_manifest_commands("missing") == []


def test_load_manifest_commands_missing_file() -> None:
    os.environ["REVERSE_PAYLOAD_MANIFESTS_PATH"] = "/nonexistent/manifests.yaml"
    assert load_manifest_commands("any") == []


def test_reverse_payload_registry_load_rules_missing_file(tmp_path: Path) -> None:
    missing = tmp_path / "no-rules.yaml"
    assert load_rules(missing) == []


def test_reverse_payload_registry_select_no_match() -> None:
    rules = [ReversePayloadRule("other-product", "*", "manifest-1")]
    assert select_manifest_id(rules, product="log-insights", error_id="X") is None


def test_reverse_payload_registry_custom_rules_file(tmp_path: Path) -> None:
    rules_path = tmp_path / "reverse_payloads.yaml"
    rules_path.write_text(
        yaml.dump(
            [{"match": {"product": "p", "error_id": "E"}, "manifest_id": "custom-id"}]
        )
    )
    rules = load_rules(rules_path)
    assert select_manifest_id(rules, product="p", error_id="E") == "custom-id"


def test_get_reverse_payload_manifest_not_found(ingestion_client) -> None:
    test_client, _ = ingestion_client
    os.environ.pop("REVERSE_PAYLOAD_ED25519_PRIVATE_KEY", None)
    os.environ.pop("REVERSE_PAYLOAD_MANIFESTS_PATH", None)
    resp = test_client.get("/api/v1/reverse-payload-manifests/unknown-manifest-id")
    assert resp.status_code == 404


def test_get_reverse_payload_manifest_signing_not_configured(ingestion_client) -> None:
    test_client, _ = ingestion_client
    os.environ.pop("REVERSE_PAYLOAD_ED25519_PRIVATE_KEY", None)
    os.environ.pop("REVERSE_PAYLOAD_MANIFESTS_PATH", None)
    resp = test_client.get("/api/v1/reverse-payload-manifests/db-conn-refused-v1")
    assert resp.status_code == 503


def test_get_reverse_payload_manifest_success(ingestion_client) -> None:
    test_client, _ = ingestion_client
    os.environ.pop("REVERSE_PAYLOAD_MANIFESTS_PATH", None)
    private_key = Ed25519PrivateKey.generate()
    os.environ["REVERSE_PAYLOAD_ED25519_PRIVATE_KEY"] = private_key.private_bytes_raw().hex()
    resp = test_client.get("/api/v1/reverse-payload-manifests/db-conn-refused-v1")
    assert resp.status_code == 200
    body = resp.json()
    assert body["algorithm"] == "ed25519"
    assert body["commands"]


def test_user_reported_wildcard_resolves_to_diagnostics_manifest() -> None:
    """user.reported.* triggers the generic diagnostics manifest regardless of
    product, so Lane B reports without an exception still get logs collected."""
    settings = get_settings()
    os.environ.pop("REVERSE_PAYLOAD_RULES_PATH", None)
    url_login = resolve_reverse_payload_url(
        settings, product="enterprise-workspace", error_id="user.reported.login_slow"
    )
    url_other = resolve_reverse_payload_url(
        settings, product="insights-desktop", error_id="user.reported.other"
    )
    assert url_login is not None and "user-report-diagnostics-v1" in url_login
    assert url_other is not None and "user-report-diagnostics-v1" in url_other


def test_user_report_diagnostics_manifest_has_commands() -> None:
    """The packaged manifest file ships allowlisted commands for the generic
    user-report bundle so the signed response always has a body."""
    os.environ.pop("REVERSE_PAYLOAD_MANIFESTS_PATH", None)
    commands = load_manifest_commands("user-report-diagnostics-v1")
    assert commands, "user-report-diagnostics-v1 manifest must define commands"
