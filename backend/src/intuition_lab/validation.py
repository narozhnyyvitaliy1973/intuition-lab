"""Hardware validation tooling (task 2.4): re-processing, bit/step analysis, reaction recording.

Everything here is lab-only diagnostics. Original raw captures are never modified; re-processing
writes new files into a separate output directory. Recordings are labelled "not an experiment".
"""

from __future__ import annotations

import asyncio
import json
import statistics
from collections import Counter
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from itertools import pairwise
from math import gcd
from pathlib import Path

from .core.clock import Clock
from .core.hashing import sha256_hex
from .core.types import CaptureSpec, RawCapture
from .signal.payload import parse_payload
from .signal.quality import QC_VERSION, CaptureMeta, QcParams, evaluate_qc
from .version import __version__

ADC_BITS = 12
SAMPLE_INTERVAL_S = 0.02

# --------------------------------------------------------------------------------------------
# Re-processing of stored captures with the current (provisional) QC rules
# --------------------------------------------------------------------------------------------


@dataclass(frozen=True)
class StoredCapture:
    raw_path: Path
    meta: dict[str, object]
    payload: bytes


def load_captures(folder: Path) -> list[StoredCapture]:
    captures = []
    for raw_path in sorted(folder.glob("*.raw")):
        meta_path = raw_path.with_suffix(".json")
        if not meta_path.is_file():
            continue
        meta = json.loads(meta_path.read_text(encoding="utf-8"))
        captures.append(StoredCapture(raw_path, meta, raw_path.read_bytes()))
    return captures


def _int(meta: dict[str, object], key: str) -> int:
    value = meta[key]
    if not isinstance(value, int):
        raise ValueError(f"metadata field {key} must be an integer")
    return value


def reprocess_capture(capture: StoredCapture) -> dict[str, object]:
    """Re-run parse + QC on the stored bytes and stored metadata (pure, reproducible)."""
    meta = capture.meta
    sha = sha256_hex(capture.payload)
    if sha != meta.get("payload_sha256"):
        return {"file": capture.raw_path.name, "error": "payload hash does not match metadata"}
    spec = meta.get("spec")
    n_samples = _int(spec, "n_samples") if isinstance(spec, dict) else 300
    rate = _int(spec, "rate_hz") if isinstance(spec, dict) else 50
    prev = meta.get("prev_payload_sha256")
    nonce = meta.get("nonce")
    cmeta = CaptureMeta(
        payload_sha256=sha,
        prev_payload_sha256=prev if isinstance(prev, str) else None,
        nonce=nonce if isinstance(nonce, int) else None,
        t_start_mono_ns=_int(meta, "t_start_mono_ns"),
        t_stop_mono_ns=_int(meta, "t_stop_mono_ns"),
    )
    params = QcParams(n_samples=n_samples, nominal_rate_hz=rate)
    qc = evaluate_qc(parse_payload(capture.payload), cmeta, params)
    old = meta.get("qc")
    old_qc = old if isinstance(old, dict) else {}
    return {
        "file": capture.raw_path.name,
        "payload_sha256": sha,
        "provenance": meta.get("provenance"),
        "original_qc": {
            "qc_version": old_qc.get("qc_version"),
            "verdict": old_qc.get("verdict"),
            "reasons": old_qc.get("reasons"),
        },
        "reprocessed_qc": qc.to_dict(),
    }


def reprocess_folder(folder: Path, out_dir: Path) -> list[dict[str, object]]:
    results = [reprocess_capture(c) for c in load_captures(folder)]
    out_dir.mkdir(parents=True, exist_ok=True)
    summary = {
        "schema": 1,
        "kind": "qc_reprocessing",
        "software": __version__,
        "qc_version": QC_VERSION,
        "qc_status": "provisional - not final scientific thresholds",
        "source_folder": folder.name,
        "originals_modified": False,
        "results": results,
    }
    (out_dir / f"reprocess_qc_{QC_VERSION}.json").write_text(
        json.dumps(summary, indent=2, sort_keys=True), encoding="utf-8"
    )
    return results


# --------------------------------------------------------------------------------------------
# 12-bit distribution and step analysis
# --------------------------------------------------------------------------------------------


@dataclass(frozen=True)
class BitAnalysis:
    n_samples: int
    distinct_values: int
    bit_one_fraction: list[float]  # index 0 = least significant bit
    low5_patterns: dict[str, int]
    step_histogram: dict[int, int]  # |difference between consecutive samples| -> count
    nonzero_step_gcd: int
    spacing_gcd: int  # gcd of differences between distinct values

    def to_dict(self) -> dict[str, object]:
        return {
            "n_samples": self.n_samples,
            "distinct_values": self.distinct_values,
            "bit_one_fraction_lsb_first": [round(f, 4) for f in self.bit_one_fraction],
            "low5_patterns": self.low5_patterns,
            "step_histogram": {str(k): v for k, v in sorted(self.step_histogram.items())},
            "nonzero_step_gcd": self.nonzero_step_gcd,
            "distinct_value_spacing_gcd": self.spacing_gcd,
        }


def _gcd_all(numbers: Sequence[int]) -> int:
    result = 0
    for n in numbers:
        result = gcd(result, n)
    return result


def analyze_bits(series: Sequence[Sequence[int]]) -> BitAnalysis:
    """`series` = one value sequence per capture (steps are computed within each capture)."""
    values = [v for s in series for v in s]
    if not values:
        raise ValueError("no samples")
    n = len(values)
    bit_fraction = [sum((v >> b) & 1 for v in values) / n for b in range(ADC_BITS)]
    low5 = Counter(format(v & 0x1F, "05b") for v in values)
    steps: Counter[int] = Counter()
    for s in series:
        steps.update(abs(b - a) for a, b in pairwise(s))
    distinct = sorted(set(values))
    return BitAnalysis(
        n_samples=n,
        distinct_values=len(distinct),
        bit_one_fraction=bit_fraction,
        low5_patterns=dict(sorted(low5.items())),
        step_histogram=dict(steps),
        nonzero_step_gcd=_gcd_all([k for k in steps if k > 0]),
        spacing_gcd=_gcd_all([b - a for a, b in pairwise(distinct)]),
    )


def assess_bits(a: BitAnalysis) -> dict[str, list[str]]:
    """Separate statements supported by the data from hypotheses that need more evidence."""
    measured: list[str] = []
    hypotheses: list[str] = []
    stuck = [b for b, f in enumerate(a.bit_one_fraction[:5]) if f > 0.95 or f < 0.05]
    measured.append(
        f"{a.n_samples} samples contain {a.distinct_values} distinct values "
        f"(of 4096 possible codes)."
    )
    measured.append(
        "Fraction of samples with bit k set (LSB first): "
        + ", ".join(f"b{k}={f:.2f}" for k, f in enumerate(a.bit_one_fraction))
        + "."
    )
    if stuck:
        measured.append(
            "Low bits " + ", ".join(f"b{b}" for b in stuck)
            + " are almost constant (>95 % or <5 % ones); in a noisy 12-bit signal they would be "
            "close to 50 %."
        )
    measured.append(
        f"Only {len(a.low5_patterns)} of 32 possible low-5-bit patterns occur: "
        + ", ".join(f"{k}:{v}" for k, v in a.low5_patterns.items()) + "."
    )
    zero = a.step_histogram.get(0, 0)
    total_steps = sum(a.step_histogram.values())
    if total_steps:
        measured.append(
            f"{zero / total_steps:.0%} of consecutive-sample steps are 0; the gcd of all nonzero "
            f"steps is {a.nonzero_step_gcd} and of distinct-value spacing {a.spacing_gcd}."
        )
    hypotheses.append(
        "The transmitted values use fewer distinct codes than 12 bits allow. Whether this is "
        "the ADC's effective resolution, a digital read-out effect (SPI timing, bit alignment, "
        "data-line idle level) or a property of the analog front end is NOT determined by "
        "these data."
    )
    hypotheses.append(
        "A slowly varying input combined with coarse steps can explain long constant runs; a test "
        "with a known varying input (or an oscilloscope on the SPI lines) is needed to decide."
    )
    return {"measured": measured, "hypotheses": hypotheses}


# --------------------------------------------------------------------------------------------
# Sensor reaction recording: rest -> deep breath -> recovery
# --------------------------------------------------------------------------------------------

PHASE_COLORS = {"rest": "#e8eef2", "breath": "#fde2c8", "recovery": "#e3f1e7"}


@dataclass(frozen=True)
class Segment:
    phase: str  # rest | breath | recovery
    seconds: float
    cue_at_s: float | None = None  # breath cue offset inside the segment


def default_reaction_plan(segment_s: float = 10.0, cue_at_s: float = 2.0) -> list[Segment]:
    """Provisional plan: 30 s rest, breath, 30 s recovery, breath, 30 s recovery."""
    rest = [Segment("rest", segment_s)] * 3
    breath = [Segment("breath", segment_s, cue_at_s)]
    recovery = [Segment("recovery", segment_s)] * 3
    return [*rest, *breath, *recovery, *breath, *recovery]


def beep_cue(pattern: Sequence[tuple[int, int]]) -> None:
    """Audible cue on Windows (frequency Hz, duration ms); silent elsewhere."""
    try:
        import winsound
    except ImportError:
        return
    for freq, dur in pattern:
        winsound.Beep(freq, dur)


async def record_reaction(
    acquire: Callable[[CaptureSpec], object],
    clock: Clock,
    plan: Sequence[Segment],
    *,
    beep: Callable[[Sequence[tuple[int, int]]], None] = beep_cue,
    say: Callable[[str], None] = print,
) -> list[dict[str, object]]:
    """Run the plan. Returns one entry per segment with its RawCapture and cue time."""
    results: list[dict[str, object]] = []
    say("Recording starts now. Sit still, hand relaxed, breathe normally.")
    await asyncio.to_thread(beep, [(880, 150), (880, 150), (880, 150)])
    for index, seg in enumerate(plan):
        cue_time: list[int] = []

        async def cue(seg: Segment = seg, sink: list[int] = cue_time) -> None:
            if seg.cue_at_s is None:
                return
            await clock.sleep(seg.cue_at_s)
            sink.append(clock.mono_ns())
            say(">>> DEEP BREATH NOW: inhale deeply, hold about 3 s, exhale slowly <<<")
            await asyncio.to_thread(beep, [(1320, 400), (1320, 400)])

        say(f"segment {index + 1}/{len(plan)}: {seg.phase} ({seg.seconds:g} s)")
        spec = CaptureSpec.from_seconds(seg.seconds)
        coro = acquire(spec)
        if not asyncio.iscoroutine(coro):
            raise TypeError("acquire must return a coroutine")
        if clock.kind == "virtual":
            # One virtual timeline cannot run two concurrent sleeps; the cue time is defined
            # relative to the segment start instead (dry runs only).
            raw = await coro
            if not isinstance(raw, RawCapture):
                raise TypeError("acquire must produce a RawCapture")
            if seg.cue_at_s is not None:
                cue_time.append(raw.t_start_mono_ns + round(seg.cue_at_s * 1e9))
        else:
            raw, _ = await asyncio.gather(coro, cue())
        if not isinstance(raw, RawCapture):
            raise TypeError("acquire must produce a RawCapture")
        results.append(
            {
                "segment": index,
                "phase": seg.phase,
                "raw": raw,
                "cue_mono_ns": cue_time[0] if cue_time else None,
            }
        )
    await asyncio.to_thread(beep, [(660, 150), (660, 150), (660, 150)])
    say("Recording finished.")
    return results


def segment_series(raw: RawCapture) -> list[tuple[float, int]]:
    """(time since segment start in s, value) using the nominal sample interval."""
    parsed = parse_payload(raw.payload)
    return [(i * SAMPLE_INTERVAL_S, row.value) for i, row in enumerate(parsed.rows)]


def analyze_reaction(segments: Sequence[dict[str, object]]) -> dict[str, object]:
    """Descriptive response per breath cue, in ADC counts (direction of the sensor unknown)."""
    rest_values: list[int] = []
    for seg in segments:
        raw = seg["raw"]
        assert isinstance(raw, RawCapture)
        if seg["phase"] == "rest":
            rest_values.extend(v for _, v in segment_series(raw))
    rest_range = (max(rest_values) - min(rest_values)) if rest_values else None
    rest_sd = statistics.pstdev(rest_values) if len(rest_values) > 1 else None

    responses = []
    for idx, seg in enumerate(segments):
        cue = seg.get("cue_mono_ns")
        raw = seg["raw"]
        assert isinstance(raw, RawCapture)
        if not isinstance(cue, int):
            continue
        cue_s = (cue - raw.t_start_mono_ns) / 1e9
        series = segment_series(raw)
        pre = [v for t, v in series if cue_s - 2.0 <= t < cue_s]
        post = [(t - cue_s, v) for t, v in series if cue_s + 0.5 <= t <= cue_s + 8.0]
        nxt = segments[idx + 1]["raw"] if idx + 1 < len(segments) else None
        if isinstance(nxt, RawCapture):  # the response may continue into the next segment
            offset = (nxt.t_start_mono_ns - cue) / 1e9
            post += [(offset + t, v) for t, v in segment_series(nxt) if offset + t <= 8.0]
        if not pre or not post:
            responses.append({"segment": idx, "error": "not enough samples around the cue"})
            continue
        baseline = statistics.median(pre)
        peak_t, peak_v = max(post, key=lambda tv: abs(tv[1] - baseline))
        deviation = peak_v - baseline
        responses.append(
            {
                "segment": idx,
                "cue_offset_in_segment_s": round(cue_s, 3),
                "baseline_median": baseline,
                "peak_value": peak_v,
                "peak_deviation": deviation,
                "peak_latency_s": round(peak_t, 2),
                "deviation_vs_rest_range": (
                    round(abs(deviation) / rest_range, 2) if rest_range else None
                ),
                "exceeds_rest_range": bool(rest_range is not None and abs(deviation) > rest_range),
            }
        )
    return {
        "units": "ADC counts (unitless; sensor direction unknown)",
        "rest_samples": len(rest_values),
        "rest_range": rest_range,
        "rest_sd": round(rest_sd, 2) if rest_sd is not None else None,
        "responses": responses,
        "note": "Descriptive sensor check only; not an experiment and not a physiological claim.",
    }


def render_svg(segments: Sequence[dict[str, object]], title: str) -> str:
    """Self-contained SVG plot: value over session time, phase bands, cue markers, gaps."""
    if not segments:
        raise ValueError("no segments")
    first = segments[0]["raw"]
    assert isinstance(first, RawCapture)
    t0 = first.t_start_mono_ns
    points: list[tuple[float, int]] = []
    bands: list[tuple[float, float, str]] = []
    cues: list[float] = []
    breaks: list[int] = []
    for seg in segments:
        raw = seg["raw"]
        assert isinstance(raw, RawCapture)
        start = (raw.t_start_mono_ns - t0) / 1e9
        series = segment_series(raw)
        breaks.append(len(points))
        points.extend((start + t, v) for t, v in series)
        end = start + (series[-1][0] if series else 0.0)
        bands.append((start, end, str(seg["phase"])))
        cue = seg.get("cue_mono_ns")
        if isinstance(cue, int):
            cues.append((cue - t0) / 1e9)
    if not points:
        raise ValueError("no samples")
    width, height, ml, mr, mt, mb = 1100, 420, 60, 20, 40, 50
    t_max = max(t for t, _ in points) or 1.0
    v_min = min(v for _, v in points)
    v_max = max(v for _, v in points)
    pad = max(8, (v_max - v_min) * 0.1)
    lo, hi = v_min - pad, v_max + pad

    def x(t: float) -> float:
        return ml + (width - ml - mr) * t / t_max

    def y(v: float) -> float:
        return mt + (height - mt - mb) * (1 - (v - lo) / (hi - lo))

    out = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
        f'viewBox="0 0 {width} {height}" font-family="sans-serif" font-size="12">',
        f'<rect width="{width}" height="{height}" fill="#ffffff"/>',
        f'<text x="{ml}" y="22" font-size="14" font-weight="bold">{title}</text>',
    ]
    for start, end, phase in bands:
        color = PHASE_COLORS.get(phase, "#eeeeee")
        out.append(
            f'<rect x="{x(start):.1f}" y="{mt}" width="{max(1.0, x(end) - x(start)):.1f}" '
            f'height="{height - mt - mb}" fill="{color}"/>'
        )
        out.append(f'<text x="{x(start) + 3:.1f}" y="{mt + 14}" fill="#555">{phase}</text>')
    for k, idx in enumerate(breaks):
        stop = breaks[k + 1] if k + 1 < len(breaks) else len(points)
        chunk = points[idx:stop]
        if len(chunk) > 1:
            path = " ".join(f"{x(t):.1f},{y(v):.1f}" for t, v in chunk)
            out.append(
                f'<polyline points="{path}" fill="none" stroke="#1d2329" stroke-width="1.2"/>'
            )
    for cue in cues:
        out.append(
            f'<line x1="{x(cue):.1f}" y1="{mt}" x2="{x(cue):.1f}" y2="{height - mb}" '
            'stroke="#c2410c" stroke-width="2" stroke-dasharray="5,3"/>'
        )
        out.append(f'<text x="{x(cue) + 4:.1f}" y="{mt + 30}" fill="#c2410c">breath cue</text>')
    for frac in (0.0, 0.5, 1.0):
        v = lo + (hi - lo) * frac
        out.append(f'<text x="5" y="{y(v) + 4:.1f}">{v:.0f}</text>')
    for t in range(0, int(t_max) + 1, 10):
        out.append(f'<text x="{x(t) - 6:.1f}" y="{height - mb + 18}">{t}s</text>')
    out.append(
        f'<text x="{ml}" y="{height - 10}" fill="#555">ADC counts (unitless, direction unknown). '
        "Gaps between segments = device download time. Sensor check, not an experiment.</text>"
    )
    out.append("</svg>")
    return "\n".join(out)
