"""Error types (design section 3.3)."""

from __future__ import annotations

from typing import Literal

DeviceErrorKind = Literal["unreachable", "timeout", "protocol", "stale", "short", "malformed"]


class DeviceError(Exception):
    """A failure while talking to a signal source. Never contains secrets or addresses."""

    def __init__(self, kind: DeviceErrorKind, message: str, hint: str | None = None) -> None:
        super().__init__(message)
        self.kind: DeviceErrorKind = kind
        self.message = message
        self.hint = hint


class ConfigError(Exception):
    """Invalid or missing configuration."""
