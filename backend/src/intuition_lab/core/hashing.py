"""Hash helpers. Canonical JSON (IL-CJSON v1) is added in milestone M1."""

from __future__ import annotations

import hashlib


def sha256_hex(data: bytes) -> str:
    """Lowercase hex SHA-256 of raw bytes."""
    return hashlib.sha256(data).hexdigest()
