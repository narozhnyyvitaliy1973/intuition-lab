"""Exact binomial statistics against the 50 % null expectation."""

from __future__ import annotations

from fractions import Fraction
from math import comb


def binom_two_sided_p(k: int, n: int) -> float:
    """Exact two-sided p-value for H0: p = 0.5."""
    if n == 0:
        return 1.0
    extreme = max(k, n - k)
    tail = sum(comb(n, i) for i in range(extreme, n + 1))
    return float(min(Fraction(1), Fraction(2 * tail, 2**n)))


def _cdf(k: int, n: int, p: float) -> float:
    return sum(comb(n, i) * p**i * (1 - p) ** (n - i) for i in range(k + 1))


def clopper_pearson(k: int, n: int, alpha: float = 0.05) -> tuple[float, float]:
    if n == 0:
        return 0.0, 1.0

    def solve(f: object, target: float, increasing: bool) -> float:
        lo, hi = 0.0, 1.0
        for _ in range(60):
            mid = (lo + hi) / 2
            value = f(mid)  # type: ignore[operator]
            if (value < target) == increasing:
                lo = mid
            else:
                hi = mid
        return (lo + hi) / 2

    lower = 0.0 if k == 0 else solve(lambda p: 1 - _cdf(k - 1, n, p), alpha / 2, True)
    upper = 1.0 if k == n else solve(lambda p: _cdf(k, n, p), alpha / 2, False)
    return lower, upper


def summarize(hits: int, n: int) -> dict[str, object]:
    lo, hi = clopper_pearson(hits, n)
    return {
        "n": n,
        "hits": hits,
        "hit_rate": hits / n if n else None,
        "ci95": [lo, hi],
        "expected_under_h0": 0.5,
    }
