"""Feature sets (integer-only, computed from the current window only).

* v1 (pilot): raw ADC counts, values x1000.
* v2 (protocol eda-p1): skin conductance in nS (GSR Click divider), within-trial baseline
  correction, simple phasic detection on 0.2 s block means:
    scl_base      mean conductance of the 2 s baseline (nS)
    delta_scl     mean(analysis) - mean(baseline) (nS)
    slope         least-squares slope of the analysis segment (nS/s)
    n_scr         number of rises >= threshold within the analysis segment
    max_scr_amp   largest rise amplitude (nS)
"""

from __future__ import annotations

from collections.abc import Callable
from itertools import pairwise
from math import isqrt

from ..core.types import Window
from .eda import block_means, to_ns

SCALE = 1000
SCR_THRESHOLD_NS = 100  # (P) protocol eda-p1

NAMES_V1 = ("delta_mean", "delta_late", "slope", "late_slope", "std", "range", "mean_abs_diff")
NAMES_V2 = ("scl_base", "delta_scl", "slope", "n_scr", "max_scr_amp")


def _mean_k(values: list[int]) -> int:
    return sum(values) * SCALE // len(values)


def _slope(values: list[int], rate_hz: int, scale: int = 1) -> int:
    """Least-squares slope in units per second (x `scale`), exact integer arithmetic."""
    n = len(values)
    sx = n * (n - 1) // 2
    sxx = (n - 1) * n * (2 * n - 1) // 6
    sy = sum(values)
    sxy = sum(i * v for i, v in enumerate(values))
    den = n * sxx - sx * sx
    if den == 0:
        return 0
    return (n * sxy - sx * sy) * rate_hz * scale // den


def _split(window: Window) -> tuple[list[int], list[int]]:
    b = list(window.samples[: window.baseline_n])
    a = list(window.samples[window.baseline_n :])
    if len(b) < 2 or len(a) < 4:
        raise ValueError("window too short for features")
    return b, a


def features_v1(window: Window) -> list[int]:
    b, a = _split(window)
    late = a[-max(2, len(a) // 4) :]
    mean_a = _mean_k(a)
    var_k2 = sum((v * SCALE - mean_a) ** 2 for v in a) // len(a)
    return [
        mean_a - _mean_k(b),
        _mean_k(late) - _mean_k(b),
        _slope(a, window.rate_hz, SCALE),
        _slope(late, window.rate_hz, SCALE),
        isqrt(var_k2),
        (max(a) - min(a)) * SCALE,
        sum(abs(y - x) for x, y in pairwise(a)) * SCALE // (len(a) - 1),
    ]


def scr_rises(values_ns: list[int], rate_hz: int, threshold: int) -> list[int]:
    """Amplitudes of rises >= threshold on 0.2 s block means (trough-to-peak, simple)."""
    means = block_means(values_ns, max(1, rate_hz // 5))
    amps: list[int] = []
    trough = means[0] if means else 0
    peak: int | None = None
    for v in means:
        if peak is None:
            if v < trough:
                trough = v
            elif v - trough >= threshold:
                peak = v
        else:
            if v > peak:
                peak = v
            elif peak - v >= threshold // 2:
                amps.append(peak - trough)
                trough, peak = v, None
    if peak is not None:
        amps.append(peak - trough)
    return amps


def features_v2(window: Window) -> list[int]:
    b, a = _split(window)
    b_ns, a_ns = to_ns(b), to_ns(a)
    base = sum(b_ns) // len(b_ns)
    rises = scr_rises(a_ns, window.rate_hz, SCR_THRESHOLD_NS)
    return [
        base,
        sum(a_ns) // len(a_ns) - base,
        _slope(a_ns, window.rate_hz),
        len(rises),
        max(rises) if rises else 0,
    ]


FEATURE_SETS: dict[str, tuple[tuple[str, ...], Callable[[Window], list[int]]]] = {
    "v1": (NAMES_V1, features_v1),
    "v2": (NAMES_V2, features_v2),
}


def feature_names(version: str) -> tuple[str, ...]:
    return FEATURE_SETS[version][0]


def extract_features(window: Window, version: str = "v2") -> list[int]:
    return FEATURE_SETS[version][1](window)
