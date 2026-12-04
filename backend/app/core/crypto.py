"""Symmetric encryption for broker credentials and other secrets at rest.

Uses Fernet (AES-128-CBC + HMAC-SHA256). The key never leaves the server
environment. Rotating ENCRYPTION_KEY requires re-encrypting stored blobs with
`MultiFernet` - see docs/SECURITY.md.
"""
from __future__ import annotations

import base64
import hashlib
import json
from typing import Any

from cryptography.fernet import Fernet, InvalidToken

from app.core.config import settings


def _derive_key() -> bytes:
    raw = settings.ENCRYPTION_KEY
    if not raw:
        # Development fallback: deterministic key derived from SECRET_KEY.
        # Production must set an explicit ENCRYPTION_KEY.
        digest = hashlib.sha256(settings.SECRET_KEY.encode()).digest()
        return base64.urlsafe_b64encode(digest)
    try:
        Fernet(raw.encode())
        return raw.encode()
    except Exception:
        digest = hashlib.sha256(raw.encode()).digest()
        return base64.urlsafe_b64encode(digest)


_fernet = Fernet(_derive_key())


def encrypt_text(plain: str) -> str:
    return _fernet.encrypt(plain.encode("utf-8")).decode("utf-8")


def decrypt_text(token: str) -> str:
    try:
        return _fernet.decrypt(token.encode("utf-8")).decode("utf-8")
    except InvalidToken as exc:
        raise ValueError("Unable to decrypt stored secret; ENCRYPTION_KEY may have changed") from exc


def encrypt_json(data: dict[str, Any]) -> str:
    return encrypt_text(json.dumps(data, separators=(",", ":"), sort_keys=True))


def decrypt_json(token: str) -> dict[str, Any]:
    return json.loads(decrypt_text(token))


def mask(value: str, keep: int = 4) -> str:
    if not value:
        return ""
    return "•" * max(0, len(value) - keep) + value[-keep:]
