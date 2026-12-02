"""Deterministic window rule: the window is the first N parsed rows (design section 6.4)."""

from __future__ import annotations

from ..core.types import Window
from .payload import ParsedCapture


def extract_window(
    parsed: ParsedCapture, n_samples: int, baseline_n: int, rate_hz: int
) -> Window | None:
    """First `n_samples` rows as a Window, or None if the capture is too short.

    Extra rows (for example after a lost stop command) are ignored here but remain in the stored
    payload and in the capture's `n_total`.
    """
    if n_samples <= 0 or not 0 <= baseline_n <= n_samples:
        raise ValueError("invalid window parameters")
    if len(parsed.rows) < n_samples:
        return None
    samples = tuple(row.value for row in parsed.rows[:n_samples])
    return Window(samples=samples, baseline_n=baseline_n, rate_hz=rate_hz)
