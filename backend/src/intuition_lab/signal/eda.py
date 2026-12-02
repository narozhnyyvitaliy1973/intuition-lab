"""EDA helpers for the MIKROE GSR Click (pure, integer arithmetic).

The board is a divider: 3.3 V -> skin -> 100 kOhm -> ground, read by the MCP3201 with a 4.096 V
reference (1 count = 1 mV). Skin conductance G = V / (100 kOhm * (3.3 V - V)), so in nS:
G = counts * 10000 / (3300 - counts). Approximate: component tolerances are not calibrated.
"""

from __future__ import annotations

from collections.abc import Sequence
from itertools import pairwise

SUPPLY_MV = 3300


def counts_to_ns(counts: int) -> int:
    c = max(0, min(counts, SUPPLY_MV - 1))
    return c * 10000 // (SUPPLY_MV - c)


def to_ns(values: Sequence[int]) -> list[int]:
    return [counts_to_ns(v) for v in values]


def block_means(values: Sequence[int], block: int) -> list[int]:
    return [sum(values[i : i + block]) // block for i in range(0, len(values) - block + 1, block)]


def motion_fraction(values_ns: Sequence[int], rate_hz: int, block_s: float,
                    rate_ns_per_s: int) -> float:
    """Fraction of consecutive 0.2 s blocks whose mean changes faster than the threshold."""
    block = max(1, round(block_s * rate_hz))
    means = block_means(values_ns, block)
    if len(means) < 2:
        return 0.0
    limit = rate_ns_per_s * block_s
    fast = sum(1 for a, b in pairwise(means) if abs(b - a) > limit)
    return fast / (len(means) - 1)
