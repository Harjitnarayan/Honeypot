import hashlib
import json
from typing import Any

GENESIS_HASH = "0" * 64


def canonical_json(data: dict[str, Any]) -> str:
    return json.dumps(data, sort_keys=True, separators=(",", ":"), default=str)


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def compute_audit_entry_hash(prev_hash: str, entry_payload: dict[str, Any]) -> str:
    serialized = f"{prev_hash}:{canonical_json(entry_payload)}"
    return sha256_text(serialized)
