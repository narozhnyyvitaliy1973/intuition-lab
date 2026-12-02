"""Keep Windows awake (system and display) while recordings or series run. No-op elsewhere."""

from __future__ import annotations

import sys

_ES_CONTINUOUS = 0x80000000
_ES_SYSTEM_REQUIRED = 0x00000001
_ES_DISPLAY_REQUIRED = 0x00000002


def keep_awake(on: bool) -> bool:
    """Must be called from the thread that runs the series (the event-loop thread)."""
    if sys.platform != "win32":
        return False
    import ctypes

    flags = _ES_CONTINUOUS | (_ES_SYSTEM_REQUIRED | _ES_DISPLAY_REQUIRED if on else 0)
    return bool(ctypes.windll.kernel32.SetThreadExecutionState(flags))
