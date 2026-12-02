"""Functional check of the measurement chain in three user-confirmed stages.

Each stage (default 30 s) is recorded as consecutive short captures (default 3 x 10 s, within the
600-sample device buffer). Raw payloads are stored verbatim; capture boundaries and the download
gaps between captures are kept and shown, never merged into a pretend-continuous stream.
"""

from __future__ import annotations

import json
import statistics
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from itertools import pairwise
from pathlib import Path
from typing import Any

from .core.clock import Clock
from .core.hashing import sha256_hex
from .core.types import CaptureSpec, RawCapture
from .devices.esp32.adapter import Esp32Source
from .signal.payload import parse_payload
from .signal.quality import QC_VERSION, CaptureMeta, QcParams, evaluate_qc
from .version import __version__

STAGES = {
    1: ("electrodes_off", "Electrodes removed, not touched"),
    2: ("electrodes_on_still", "Electrodes on, fingers still"),
    3: ("electrodes_on_moving", "Electrodes on, fingers moving"),
}
SAMPLE_S = 0.02
COLORS = {1: "#64748b", 2: "#0f766e", 3: "#c2410c"}


def last_capture(session_dir: Path) -> tuple[str | None, int | None]:
    """Hash and nonce of the newest capture in the whole session (stale-buffer check)."""
    newest: tuple[int, str, int | None] | None = None
    for meta_path in session_dir.glob("stage*/**/cap*.json"):
        meta = json.loads(meta_path.read_text(encoding="utf-8"))
        key = int(meta["recorded_order"])
        if newest is None or key > newest[0]:
            newest = (key, meta["payload_sha256"], meta.get("nonce"))
    return (newest[1], newest[2]) if newest else (None, None)


def _order_counter(session_dir: Path) -> int:
    return len(list(session_dir.glob("stage*/**/cap*.json")))


async def record_stage(
    source: Esp32Source,
    clock: Clock,
    session_dir: Path,
    stage: int,
    *,
    captures: int = 3,
    capture_s: float = 10.0,
    provenance: str,
    transport: str,
    settle_s: float = 0.0,
    before_recording: Callable[[], Awaitable[None]] | None = None,
    after_recording: Callable[[], Awaitable[None]] | None = None,
) -> dict[str, Any]:
    name, description = STAGES[stage]
    stage_dir = session_dir / f"stage{stage}_{name}"
    if stage_dir.exists() and any(stage_dir.iterdir()):
        raise FileExistsError(f"stage {stage} already recorded in {session_dir.name}")
    stage_dir.mkdir(parents=True, exist_ok=True)
    settle_captures = 0
    if settle_s > 0:
        # The settling period is recorded too (so the decay of the movement transient is
        # visible), but kept in a separate folder and excluded from the stage statistics.
        settle_captures = max(1, round(settle_s / capture_s))
        settle_dir = stage_dir / "settle"
        settle_dir.mkdir()
        await _capture_series(source, session_dir, settle_dir, settle_captures, capture_s,
                              stage, f"{name}_settling", provenance, transport)
        (settle_dir / "plot.svg").write_text(
            render_stage_svg(settle_dir, stage, title_suffix=" - settling (excluded)"),
            encoding="utf-8")
    if before_recording is not None:
        await before_recording()
    await _capture_series(source, session_dir, stage_dir, captures, capture_s, stage, name,
                          provenance, transport)
    if after_recording is not None:
        await after_recording()
    summary = summarize_stage(stage_dir)
    summary.update({"stage": stage, "stage_name": name, "description": description,
                    "settle_seconds_before_recording": settle_s,
                    "settle_captures_recorded_separately": settle_captures,
                    "recorded_utc": clock.utc_iso(), "software": __version__,
                    "qc_version": QC_VERSION})
    (stage_dir / "stage_summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    (stage_dir / "plot.svg").write_text(render_stage_svg(stage_dir, stage), encoding="utf-8")
    return summary


async def _capture_series(
    source: Esp32Source,
    session_dir: Path,
    folder: Path,
    captures: int,
    capture_s: float,
    stage: int,
    name: str,
    provenance: str,
    transport: str,
) -> None:
    prev_hash, _ = last_capture(session_dir)
    order = _order_counter(session_dir)
    spec = CaptureSpec.from_seconds(capture_s)
    for index in range(captures):
        raw = await source.acquire(spec)
        sha = sha256_hex(raw.payload)
        parsed = parse_payload(raw.payload)
        qc = evaluate_qc(
            parsed,
            CaptureMeta(sha, prev_hash, raw.nonce, raw.t_start_mono_ns, raw.t_stop_mono_ns),
            QcParams(n_samples=spec.n_samples),
        )
        stem = f"cap{index + 1:02d}_n{raw.nonce}"
        (folder / f"{stem}.raw").write_bytes(raw.payload)
        entry = {
            "schema": 1,
            "kind": "tract_check_capture",
            "label": "functional device check, not an experiment",
            "stage": stage,
            "stage_name": name,
            "capture_index": index + 1,
            "recorded_order": order + index + 1,
            "provenance": provenance,
            "transport": transport,
            "run_id": raw.run_id,
            "nonce": raw.nonce,
            "payload_sha256": sha,
            "prev_payload_sha256": prev_hash,
            "n_bytes": len(raw.payload),
            "t_start_mono_ns": raw.t_start_mono_ns,
            "t_stop_mono_ns": raw.t_stop_mono_ns,
            "spec": {"n_samples": spec.n_samples, "rate_hz": spec.rate_hz,
                     "window_s": spec.window_s},
            "source_meta": raw.source_meta,
            "qc": qc.to_dict(),
        }
        (folder / f"{stem}.json").write_text(json.dumps(entry, indent=2), encoding="utf-8")
        prev_hash = sha


@dataclass(frozen=True)
class LoadedCapture:
    meta: dict[str, Any]
    payload: bytes

    @property
    def raw(self) -> RawCapture:
        m = self.meta
        return RawCapture(self.payload, m["t_start_mono_ns"], m["t_stop_mono_ns"], m["run_id"],
                          m["nonce"], m["source_meta"])


def load_stage(stage_dir: Path) -> list[LoadedCapture]:
    caps = []
    for meta_path in sorted(stage_dir.glob("cap*.json")):
        meta = json.loads(meta_path.read_text(encoding="utf-8"))
        payload = meta_path.with_suffix(".raw").read_bytes()
        caps.append(LoadedCapture(meta, payload))
    return caps


def summarize_stage(stage_dir: Path) -> dict[str, Any]:
    """Statistics over the first N samples (window) of every capture, plus transport checks."""
    caps = load_stage(stage_dir)
    values: list[int] = []
    repeats = 0
    pairs = 0
    per_capture = []
    problems: list[str] = []
    gaps_s: list[float] = []
    for cap in caps:
        m = cap.meta
        parsed = parse_payload(cap.payload)
        n = m["spec"]["n_samples"]
        window = [r.value for r in parsed.rows[:n]]
        values.extend(window)
        same = sum(1 for a, b in pairwise(window) if a == b)
        repeats += same
        pairs += max(0, len(window) - 1)
        metrics = m["qc"]["metrics"]
        if sha256_hex(cap.payload) != m["payload_sha256"]:
            problems.append(f"capture {m['capture_index']}: stored payload hash mismatch")
        if parsed.malformed_count:
            problems.append(f"capture {m['capture_index']}: {parsed.malformed_count} malformed")
        if len(parsed.rows) < n:
            problems.append(f"capture {m['capture_index']}: only {len(parsed.rows)} rows")
        if not parsed.nominal_ok:
            problems.append(f"capture {m['capture_index']}: non-nominal sample numbering")
        if (metrics.get("nonce_fraction") or 0) < 0.9:
            problems.append(f"capture {m['capture_index']}: marker/nonce mismatch")
        if m["prev_payload_sha256"] == m["payload_sha256"]:
            problems.append(f"capture {m['capture_index']}: stale buffer (same payload)")
        per_capture.append({
            "capture": m["capture_index"], "rows": len(parsed.rows),
            "effective_rate_hz": metrics.get("effective_rate_hz"),
            "nonce_fraction": metrics.get("nonce_fraction"),
            "min": min(window) if window else None, "max": max(window) if window else None,
            "qc_verdict": m["qc"]["verdict"], "qc_reasons": m["qc"]["reasons"],
            "qc_warnings": m["qc"].get("warnings", []),
        })
    for a, b in pairwise(caps):
        gaps_s.append((b.meta["t_start_mono_ns"] - a.meta["t_stop_mono_ns"]) / 1e9)
    return {
        "captures": len(caps),
        "samples": len(values),
        "min": min(values) if values else None,
        "max": max(values) if values else None,
        "mean": round(statistics.fmean(values), 2) if values else None,
        "sd": round(statistics.pstdev(values), 2) if len(values) > 1 else None,
        "range": (max(values) - min(values)) if values else None,
        "distinct_values": len(set(values)),
        "repeat_fraction": round(repeats / pairs, 4) if pairs else None,
        "fraction_at_4095": round(sum(v == 4095 for v in values) / len(values), 4) if values
        else None,
        "fraction_at_0": round(sum(v == 0 for v in values) / len(values), 4) if values else None,
        "gaps_between_captures_s": [round(g, 3) for g in gaps_s],
        "transport_problems": problems,
        "per_capture": per_capture,
    }


# ------------------------------------------------------------------------------- plotting


def _series(stage_dir: Path) -> list[list[tuple[float, int]]]:
    """Per capture: (seconds since stage start, value); the gap between captures is preserved."""
    caps = load_stage(stage_dir)
    if not caps:
        return []
    t0 = caps[0].meta["t_start_mono_ns"]
    out = []
    for cap in caps:
        start = (cap.meta["t_start_mono_ns"] - t0) / 1e9
        rows = parse_payload(cap.payload).rows
        out.append([(start + i * SAMPLE_S, r.value) for i, r in enumerate(rows)])
    return out


def _panel(series: list[list[tuple[float, int]]], *, x0: float, y0: float, w: float, h: float,
           lo: float, hi: float, t_max: float, color: str, title: str) -> list[str]:
    def x(t: float) -> float:
        return x0 + w * t / t_max

    def y(v: float) -> float:
        return y0 + h * (1 - (v - lo) / (hi - lo))

    out = [f'<rect x="{x0}" y="{y0}" width="{w}" height="{h}" fill="#f8fafc" stroke="#cbd5e1"/>',
           f'<text x="{x0}" y="{y0 - 6}" font-weight="bold">{title}</text>']
    for k, chunk in enumerate(series):
        if not chunk:
            continue
        pts = " ".join(f"{x(t):.1f},{y(v):.1f}" for t, v in chunk)
        out.append(f'<polyline points="{pts}" fill="none" stroke="{color}" stroke-width="1.2"/>')
        if k + 1 < len(series) and series[k + 1]:
            gx0, gx1 = x(chunk[-1][0]), x(series[k + 1][0][0])
            out.append(f'<rect x="{gx0:.1f}" y="{y0}" width="{max(1.0, gx1 - gx0):.1f}" '
                       f'height="{h}" fill="#fecaca" opacity="0.6"/>')
            out.append(f'<text x="{gx0:.1f}" y="{y0 + h - 4}" font-size="10" fill="#991b1b">'
                       "gap</text>")
    for frac in (0.0, 0.5, 1.0):
        v = lo + (hi - lo) * frac
        out.append(f'<text x="{x0 - 44}" y="{y(v) + 4:.1f}" font-size="11">{v:.0f}</text>')
    for t in range(0, int(t_max) + 1, 5):
        out.append(f'<text x="{x(t) - 6:.1f}" y="{y0 + h + 14}" font-size="11">{t}s</text>')
    return out


def _range(series: list[list[tuple[float, int]]]) -> tuple[float, float, float]:
    vals = [v for chunk in series for _, v in chunk]
    ts = [t for chunk in series for t, _ in chunk]
    lo, hi = min(vals), max(vals)
    pad = max(8.0, (hi - lo) * 0.1)
    return lo - pad, hi + pad, max(ts) or 1.0


def _svg(width: int, height: int, body: list[str], footer: str) -> str:
    return "\n".join(
        [f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
         f'viewBox="0 0 {width} {height}" font-family="sans-serif" font-size="12">',
         f'<rect width="{width}" height="{height}" fill="#ffffff"/>', *body,
         f'<text x="60" y="{height - 8}" fill="#555" font-size="11">{footer}</text>', "</svg>"]
    )


FOOTER = ("ADC counts (unitless). Red bands = download gaps between captures (no data). "
          "Functional device check, not an experiment.")


def render_stage_svg(stage_dir: Path, stage: int, title_suffix: str = "") -> str:
    series = _series(stage_dir)
    lo, hi, t_max = _range(series)
    title = f"Stage {stage}: {STAGES[stage][1]}{title_suffix}"
    body = _panel(series, x0=60, y0=40, w=1000, h=300, lo=lo, hi=hi, t_max=t_max,
                  color=COLORS[stage], title=title)
    return _svg(1100, 400, body, FOOTER)


def render_comparison_svg(session_dir: Path) -> str:
    stage_dirs = {s: session_dir / f"stage{s}_{STAGES[s][0]}" for s in STAGES}
    present = {s: _series(d) for s, d in stage_dirs.items() if d.is_dir() and _series(d)}
    if not present:
        raise ValueError("no stages recorded")
    all_series = [chunk for series in present.values() for chunk in series]
    lo, hi, _ = _range(all_series)
    t_max = max(_range(series)[2] for series in present.values())
    body: list[str] = ['<text x="60" y="20" font-size="14" font-weight="bold">'
                       "Measurement chain check: three stages on a common value axis</text>"]
    for row, (stage, series) in enumerate(sorted(present.items())):
        body += _panel(series, x0=60, y0=50 + row * 190, w=1000, h=140, lo=lo, hi=hi,
                       t_max=t_max, color=COLORS[stage], title=f"Stage {stage}: {STAGES[stage][1]}")
    return _svg(1100, 50 + 190 * len(present) + 20, body, FOOTER)


def assess(summaries: dict[int, dict[str, Any]]) -> dict[str, Any]:
    """Descriptive comparison for the report; thresholds are explicit and descriptive only."""
    findings: list[str] = []
    problems = [p for s in summaries.values() for p in s["transport_problems"]]
    s1, s2, s3 = (summaries.get(k) for k in (1, 2, 3))
    differs = None
    if s1 and s2 and s1["mean"] is not None and s2["mean"] is not None:
        diff = abs(s1["mean"] - s2["mean"])
        spread = max(s2["sd"] or 0.0, 1.0)
        differs = diff > 10 * spread or (s1["fraction_at_4095"] or 0) - (
            s2["fraction_at_4095"] or 0) > 0.5
        findings.append(f"off vs on: mean {s1['mean']} vs {s2['mean']} (|diff| {diff:.1f} "
                        f"counts; stage-2 sd {s2['sd']}); differs: {differs}")
    responds = None
    if s2 and s3 and s2["range"] is not None and s3["range"] is not None:
        responds = s3["range"] > 2 * max(s2["range"], 1) or (s3["sd"] or 0) > 2 * max(
            s2["sd"] or 0.0, 1.0)
        findings.append(f"still vs moving: range {s2['range']} vs {s3['range']}, sd {s2['sd']} "
                        f"vs {s3['sd']}; responds to movement: {responds}")
    if problems:
        verdict = "fault detected"
    elif differs and responds:
        verdict = "device works"
    elif differs or responds:
        verdict = "device works with limitations"
    else:
        verdict = "fault detected" if differs is False and responds is False else "inconclusive"
    return {"findings": findings, "transport_problems": problems, "off_on_differs": differs,
            "responds_to_movement": responds, "verdict": verdict,
            "criteria": "differs: |mean_off - mean_on| > 10 x sd_on, or >50 % more full-scale "
                        "samples when off; responds: range_moving > 2 x range_still or "
                        "sd_moving > 2 x sd_still (descriptive, provisional)"}
