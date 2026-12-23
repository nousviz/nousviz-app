"""
At-rest protection for the password stored in ``connections.config``.

Named connections (MySQL / ClickHouse / Postgres) keep their settings in a
JSONB column. The password used to be stored there as plain text, so anyone
who could read the row (a SQL query, a backup, a DB dump) saw it. It is now
stored as ``enc:v1:<base64(nonce + AES-256-GCM ciphertext)>`` using the same
``NOUSVIZ_ENCRYPTION_KEY`` that protects the ``credentials`` table.

* ``seal_config``   - call before writing a config to the database.
* ``reveal_config`` - call after reading one, right before connecting.

Both are idempotent and tolerate legacy plaintext rows, so existing
connections keep working and are sealed the next time they are saved
(or immediately via ``scripts/encrypt_connection_secrets.py``).
"""
from __future__ import annotations

import base64
from typing import Any

PREFIX = "enc:v1:"
MASK = "••••••••"
_NONCE = 12


def is_sealed(value: Any) -> bool:
    return isinstance(value, str) and value.startswith(PREFIX)


def seal(value: Any) -> Any:
    """Encrypt a plaintext password. Empty, masked or already-sealed values pass through."""
    if not isinstance(value, str) or not value or value == MASK or is_sealed(value):
        return value
    from core.connections.encryption import encrypt
    ciphertext, nonce = encrypt(value)
    return PREFIX + base64.b64encode(nonce + ciphertext).decode("ascii")


def reveal(value: Any) -> Any:
    """Decrypt a sealed password. Plaintext (legacy) values pass through."""
    if not is_sealed(value):
        return value
    from core.connections.encryption import decrypt
    raw = base64.b64decode(value[len(PREFIX):])
    return decrypt(raw[_NONCE:], raw[:_NONCE])


def seal_config(cfg: dict | None) -> dict:
    out = dict(cfg or {})
    if "password" in out:
        out["password"] = seal(out["password"])
    return out


def reveal_config(cfg: dict | None) -> dict:
    out = dict(cfg or {})
    if "password" in out:
        out["password"] = reveal(out["password"])
    return out
