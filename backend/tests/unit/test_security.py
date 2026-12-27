import pytest

from app.security.crypto import decrypt_secret, encrypt_secret
from app.security.hashing import GENESIS_HASH, compute_audit_entry_hash


def test_credential_encryption_roundtrip():
    secret = "telegram-bot-token-example"
    encrypted = encrypt_secret(secret)
    assert encrypted != secret
    assert decrypt_secret(encrypted) == secret


def test_credential_decryption_rejects_tampering():
    encrypted = encrypt_secret("sensitive-token")
    tampered = encrypted[:-2] + ("AA" if encrypted[-2:] != "AA" else "BB")
    with pytest.raises(ValueError):
        decrypt_secret(tampered)


def test_audit_entry_hash_chain_is_deterministic_and_sensitive():
    payload = {"action": "CASE_CREATED", "case_number": "TN-HP-2026-0001"}
    h1 = compute_audit_entry_hash(GENESIS_HASH, payload)
    h2 = compute_audit_entry_hash(GENESIS_HASH, payload)
    h3 = compute_audit_entry_hash(GENESIS_HASH, {"action": "CASE_TAMPERED", "case_number": "TN-HP-2026-0001"})
    assert h1 == h2
    assert h1 != h3
    assert len(h1) == 64
