from cryptography.fernet import Fernet, InvalidToken

from app.config import get_settings


def _get_fernet() -> Fernet:
    key = get_settings().master_encryption_key
    if not key:
        raise RuntimeError(
            "MASTER_ENCRYPTION_KEY is missing. Generate a Fernet key and set it in .env."
        )
    return Fernet(key.encode("utf-8"))


def encrypt_secret(plaintext: str) -> str:
    """Encrypt connector credentials at rest using Fernet (AES-128-CBC + HMAC-SHA256)."""
    return _get_fernet().encrypt(plaintext.encode("utf-8")).decode("utf-8")


def decrypt_secret(ciphertext: str) -> str:
    """Decrypt stored connector credentials. Raises ValueError if tampered or wrong key."""
    try:
        return _get_fernet().decrypt(ciphertext.encode("utf-8")).decode("utf-8")
    except InvalidToken as exc:
        raise ValueError("Failed to decrypt credential: invalid token or key") from exc
