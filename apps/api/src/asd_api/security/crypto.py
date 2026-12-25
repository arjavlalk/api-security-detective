"""Password hashing, token signing, and Fernet credential encryption."""

from __future__ import annotations

import base64
import hashlib
import hmac
import secrets
from functools import lru_cache

from cryptography.fernet import Fernet

from asd_api.config import settings

_EPHEMERAL_SECRET = secrets.token_bytes(32)
_EPHEMERAL_FERNET_KEY = Fernet.generate_key()


def hash_password(password: str) -> str:
    """Hash a password using PBKDF2-HMAC-SHA256 with a random salt."""
    salt = secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt.encode("utf-8"), 120_000)
    return f"pbkdf2_sha256${salt}${digest.hex()}"


def verify_password(password: str, stored_hash: str) -> bool:
    """Verify a password against a stored PBKDF2-HMAC-SHA256 hash."""
    try:
        scheme, salt, expected_hex = stored_hash.split("$", 2)
    except ValueError:
        return False
    if scheme != "pbkdf2_sha256":
        return False
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt.encode("utf-8"), 120_000)
    return hmac.compare_digest(digest.hex(), expected_hex)


def hash_api_token(raw_token: str) -> str:
    """Return a keyed SHA-256 hash of a bearer token for storage."""
    key = settings.secret_key.encode("utf-8") if settings.secret_key else _EPHEMERAL_SECRET
    return hmac.new(key, raw_token.encode("utf-8"), hashlib.sha256).hexdigest()


@lru_cache(maxsize=1)
def _get_fernet() -> Fernet:
    if settings.encryption_key:
        raw = settings.encryption_key.encode("utf-8")
        try:
            return Fernet(raw)
        except Exception:
            derived = base64.urlsafe_b64encode(hashlib.sha256(raw).digest())
            return Fernet(derived)
    return Fernet(_EPHEMERAL_FERNET_KEY)


def encrypt_secret(plaintext: str) -> str:
    """Encrypt sensitive test credentials before database persistence."""
    return _get_fernet().encrypt(plaintext.encode("utf-8")).decode("ascii")


def decrypt_secret(ciphertext: str) -> str:
    """Decrypt stored test credentials for controlled worker execution only."""
    return _get_fernet().decrypt(ciphertext.encode("ascii")).decode("utf-8")
