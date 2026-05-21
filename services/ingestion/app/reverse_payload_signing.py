"""Ed25519 signing for reverse-payload manifests served to collectors."""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any, Optional

import yaml
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey


def _load_private_key() -> Optional[Ed25519PrivateKey]:
    raw = os.environ.get("REVERSE_PAYLOAD_ED25519_PRIVATE_KEY", "")
    if not raw:
        return None
    try:
        key_bytes = bytes.fromhex(raw.strip())
        return Ed25519PrivateKey.from_private_bytes(key_bytes)
    except ValueError:
        return None


def sign_manifest_payload(commands: list[str]) -> Optional[dict[str, Any]]:
    """Build signed manifest body returned to log-collector."""
    private_key = _load_private_key()
    if private_key is None:
        return None

    payload_obj = {"version": 1, "commands": commands}
    signed_payload = json.dumps(payload_obj, separators=(",", ":"), sort_keys=True)
    signature = private_key.sign(signed_payload.encode("utf-8"))
    return {
        "version": 1,
        "commands": commands,
        "signed_payload": signed_payload,
        "signature": signature.hex(),
        "algorithm": "ed25519",
    }


def public_key_hex() -> Optional[str]:
    private_key = _load_private_key()
    if private_key is None:
        return os.environ.get("REVERSE_PAYLOAD_ED25519_PUBLIC_KEY")
    return private_key.public_key().public_bytes_raw().hex()


def _manifests_path() -> Path:
    return Path(__file__).resolve().parents[1] / "config" / "reverse_payload_manifests.yaml"


def load_manifest_commands(manifest_id: str) -> list[str]:
    path = Path(os.environ.get("REVERSE_PAYLOAD_MANIFESTS_PATH", str(_manifests_path())))
    if not path.is_file():
        return []
    data = yaml.safe_load(path.read_text()) or {}
    commands = data.get(manifest_id)
    if isinstance(commands, list):
        return [str(c) for c in commands]
    return []
