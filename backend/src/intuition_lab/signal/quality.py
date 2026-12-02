"""Pure quality gate over a parsed capture and its stored metadata (design sections 6.4-6.5).

All thresholds are provisional defaults (P) until locked in the preregistration.

QC version history (provisional rules, not final scientific thresholds):
* "1"   - a flat run longer than 100 samples voided the capture.
* "2-p" - only a completely constant window voids the capture (`constant_window`); long flat
          runs produce the warning `low_variability`, which never voids a capture.
* "3-p" - as 2-p, plus `motion_artifact`: the capture fails if more than `motion_max_fraction`
          of 0.2 s blocks change faster than `motion_rate_ns_per_s` (protocol eda-p1).
* "4-p" - a constant window is only a warning (real still recordings can be constant for 10 s
          at the board's step size); `no_contact` fails if the mean is below `min_contact_ns`.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, field
from typing import Literal

from .eda import motion_fraction, to_ns
from .payload import ParsedCapture

QC_VERSION = "4-p"

MetricValue = int | float | bool | None


@dataclass(frozen=True, slots=True)
class QcParams:
    n_samples: int = 300
    nominal_rate_hz: int = 50
    max_total_rows: int = 600
    rate_tolerance: float = 0.10
    adc_min: int = 0
    adc_max: int = 4095
    max_malformed: int = 0
    low_variability_run: int = 100  # warning threshold only (P)
    max_saturation_run: int = 10
    min_nonce_fraction: float = 0.9
    motion_block_s: float = 0.2  # (P) protocol eda-p1
    motion_rate_ns_per_s: int = 600
    motion_max_fraction: float = 0.20
    min_contact_ns: int = 500  # (P) below 0.5 uS = no electrode contact


@dataclass(frozen=True, slots=True)
class CaptureMeta:
    payload_sha256: str
    prev_payload_sha256: str | None
    nonce: int | None
    t_start_mono_ns: int
    t_stop_mono_ns: int


@dataclass(frozen=True, slots=True)
class QcResult:
    verdict: Literal["pass", "fail"]
    reasons: tuple[str, ...]
    metrics: dict[str, MetricValue]
    warnings: tuple[str, ...] = field(default=())

    def to_dict(self) -> dict[str, object]:
        return {
            "qc_version": QC_VERSION,
            "verdict": self.verdict,
            "reasons": list(self.reasons),
            "warnings": list(self.warnings),
            "metrics": dict(self.metrics),
        }


def longest_equal_run(values: Sequence[int]) -> int:
    best = 0
    current = 0
    previous: int | None = None
    for value in values:
        current = current + 1 if previous is not None and value == previous else 1
        best = max(best, current)
        previous = value
    return best


def _longest_true_run(flags: Sequence[bool]) -> int:
    best = 0
    current = 0
    for flag in flags:
        current = current + 1 if flag else 0
        best = max(best, current)
    return best


def evaluate_qc(parsed: ParsedCapture, meta: CaptureMeta, params: QcParams) -> QcResult:
    reasons: list[str] = []
    warnings: list[str] = []
    rows = parsed.rows
    n_total = len(rows)
    window_rows = rows[: params.n_samples]
    values = [r.value for r in window_rows]

    if n_total < params.n_samples:
        reasons.append("too_few_rows")
    if n_total > params.max_total_rows:
        reasons.append("too_many_rows")

    duration_s = (meta.t_stop_mono_ns - meta.t_start_mono_ns) / 1_000_000_000
    effective_rate: float | None = None
    if duration_s <= 0:
        reasons.append("bad_timing")
    else:
        effective_rate = n_total / duration_s
        deviation = abs(effective_rate - params.nominal_rate_hz) / params.nominal_rate_hz
        if deviation > params.rate_tolerance:
            reasons.append("rate_out_of_range")

    if any(v < params.adc_min or v > params.adc_max for v in values):
        reasons.append("value_out_of_range")
    if parsed.malformed_count > params.max_malformed:
        reasons.append("malformed_lines")

    flat_run = longest_equal_run(values)
    distinct = len(set(values))
    mean_ns = (sum(to_ns(values)) // len(values)) if values else 0
    if values and mean_ns < params.min_contact_ns:
        reasons.append("no_contact")  # electrodes off or open circuit
    elif len(values) >= params.n_samples and distinct == 1:
        warnings.append("constant_window")  # a very still subject with coarse steps
    elif flat_run > params.low_variability_run:
        warnings.append("low_variability")

    saturation_run = _longest_true_run([v in (params.adc_min, params.adc_max) for v in values])
    if saturation_run > params.max_saturation_run:
        reasons.append("saturation_run")

    motion = motion_fraction(to_ns(values), params.nominal_rate_hz, params.motion_block_s,
                             params.motion_rate_ns_per_s)
    if motion > params.motion_max_fraction:
        reasons.append("motion_artifact")

    nonce_fraction: float | None
    if meta.nonce is None:
        nonce_fraction = None
        reasons.append("no_nonce")
    elif not window_rows:
        nonce_fraction = 0.0
        reasons.append("nonce_fraction_low")
    else:
        matching = sum(1 for r in window_rows if r.marker == meta.nonce)
        nonce_fraction = matching / len(window_rows)
        if nonce_fraction < params.min_nonce_fraction:
            reasons.append("nonce_fraction_low")

    if meta.prev_payload_sha256 is not None and meta.prev_payload_sha256 == meta.payload_sha256:
        reasons.append("stale_payload")

    metrics: dict[str, MetricValue] = {
        "n_total": n_total,
        "n_window": len(window_rows),
        "malformed_count": parsed.malformed_count,
        "nominal_ok": parsed.nominal_ok,
        "duration_s": duration_s,
        "effective_rate_hz": effective_rate,
        "nonce_fraction": nonce_fraction,
        "value_min": min(values) if values else None,
        "value_max": max(values) if values else None,
        "value_mean": (sum(values) / len(values)) if values else None,
        "distinct_values": distinct,
        "longest_flat_run": flat_run,
        "longest_saturation_run": saturation_run,
        "motion_fraction": round(motion, 4),
        "mean_ns": mean_ns if values else None,
    }
    return QcResult(
        verdict="pass" if not reasons else "fail",
        reasons=tuple(reasons),
        metrics=metrics,
        warnings=tuple(warnings),
    )
