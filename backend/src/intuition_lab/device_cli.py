"""`il device self-test` and `il device capture`: check the instrument and save raw captures.

Output never contains the device address. Fake-transport runs are clearly labelled and stored
in a separate directory; they are never real measurements.
"""

from __future__ import annotations

import argparse
import asyncio
import json
from dataclasses import dataclass, replace
from pathlib import Path

from . import tract
from .config import Settings, load_settings
from .core.clock import Clock, SystemClock, VirtualClock
from .core.errors import ConfigError, DeviceError
from .core.hashing import sha256_hex
from .core.types import CaptureSpec, RawCapture
from .devices.esp32.adapter import Esp32Source
from .devices.esp32.config import Esp32Config
from .devices.esp32.fake import FakeEsp32Transport
from .devices.esp32.nonce import NonceAllocator
from .devices.esp32.transport import Esp32Transport, SocketTransport
from .signal.payload import PARSER_VERSION, ParsedCapture, parse_payload
from .signal.quality import QC_VERSION, CaptureMeta, QcParams, QcResult, evaluate_qc
from .validation import (
    analyze_bits,
    analyze_reaction,
    assess_bits,
    beep_cue,
    default_reaction_plan,
    load_captures,
    record_reaction,
    render_svg,
    reprocess_folder,
)
from .version import __version__

EXIT_OK = 0
EXIT_QC_FAIL = 1
EXIT_DEVICE_ERROR = 2
EXIT_CONFIG_ERROR = 3


@dataclass(frozen=True)
class CaptureReport:
    raw: RawCapture
    parsed: ParsedCapture
    qc: QcResult
    payload_sha256: str
    provenance: str
    transport_kind: str
    spec: CaptureSpec
    raw_path: Path | None
    meta_path: Path | None


def load_previous(out_dir: Path) -> tuple[str | None, int | None]:
    """Payload hash and nonce of the newest saved capture in `out_dir` (freshness across runs)."""
    if not out_dir.is_dir():
        return None, None
    for path in sorted(out_dir.glob("*.json"), reverse=True):
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            sha = data["payload_sha256"]
            nonce = data.get("nonce")
            if isinstance(sha, str):
                return sha, nonce if isinstance(nonce, int) else None
        except (OSError, ValueError, KeyError):
            continue
    return None, None


def evaluate_capture(
    raw: RawCapture, spec: CaptureSpec, prev_hash: str | None
) -> tuple[ParsedCapture, QcResult, str]:
    """Persistence-independent evaluation: parse and QC are pure functions of the stored bytes."""
    sha = sha256_hex(raw.payload)
    parsed = parse_payload(raw.payload)
    meta = CaptureMeta(
        payload_sha256=sha,
        prev_payload_sha256=prev_hash,
        nonce=raw.nonce,
        t_start_mono_ns=raw.t_start_mono_ns,
        t_stop_mono_ns=raw.t_stop_mono_ns,
    )
    params = QcParams(n_samples=spec.n_samples, nominal_rate_hz=spec.rate_hz)
    qc = evaluate_qc(parsed, meta, params)
    return parsed, qc, sha


def save_capture(
    report_dir: Path, clock: Clock, report: CaptureReport, prev_hash: str | None
) -> tuple[Path, Path]:
    """Write the verbatim payload (.raw) and a metadata file (.json). No addresses are stored."""
    report_dir.mkdir(parents=True, exist_ok=True)
    stamp = clock.utc_iso().replace("-", "").replace(":", "").replace(".", "")
    stem = f"{stamp}_n{report.raw.nonce}"
    raw_path = report_dir / f"{stem}.raw"
    meta_path = report_dir / f"{stem}.json"
    raw_path.write_bytes(report.raw.payload)
    metadata = {
        "schema": 1,
        "kind": "raw_capture",
        "software": __version__,
        "created_utc": clock.utc_iso(),
        "provenance": report.provenance,
        "transport": report.transport_kind,
        "run_id": report.raw.run_id,
        "nonce": report.raw.nonce,
        "payload_sha256": report.payload_sha256,
        "prev_payload_sha256": prev_hash,
        "n_bytes": len(report.raw.payload),
        "t_start_mono_ns": report.raw.t_start_mono_ns,
        "t_stop_mono_ns": report.raw.t_stop_mono_ns,
        "spec": {
            "n_samples": report.spec.n_samples,
            "rate_hz": report.spec.rate_hz,
            "window_s": report.spec.window_s,
        },
        "source_meta": report.raw.source_meta,
        "parser_version": PARSER_VERSION,
        "qc_version": QC_VERSION,
        "qc": report.qc.to_dict(),
    }
    meta_path.write_text(json.dumps(metadata, indent=2, sort_keys=True), encoding="utf-8")
    return raw_path, meta_path


def format_verdict(qc: QcResult) -> str:
    failed = f"QC       : FAIL ({', '.join(qc.reasons)})"
    text = "QC       : PASS" if qc.verdict == "pass" else failed
    if qc.warnings:
        text += f"  warnings: {', '.join(qc.warnings)}"
    return text + f"  [qc {QC_VERSION}, provisional]"


def _fmt(value: object, digits: int = 2) -> str:
    return f"{value:.{digits}f}" if isinstance(value, float) else str(value)


def format_report(report: CaptureReport) -> list[str]:
    m = report.qc.metrics
    real = report.transport_kind == "socket"
    source = (
        "REAL ESP32 (socket transport)"
        if real
        else "FAKE TRANSPORT - software simulation, NOT the physical device"
    )
    lines = [
        f"source   : {source}",
        f"request  : {report.spec.window_s:g} s window ({report.spec.n_samples} samples "
        f"@ {report.spec.rate_hz} Hz nominal)",
        f"rows     : total {m['n_total']}, window {m['n_window']}, "
        f"malformed {m['malformed_count']}, "
        f"nominal timing {'ok' if m['nominal_ok'] else 'NOT ok'}",
        f"timing   : {_fmt(m['duration_s'], 3)} s between S and E, "
        f"effective rate {_fmt(m['effective_rate_hz'], 1)} Hz",
        f"values   : min {m['value_min']}, max {m['value_max']}, mean {_fmt(m['value_mean'], 1)} "
        "(ADC counts, range 0-4095)",
        f"flat/sat : longest flat run {m['longest_flat_run']}, "
        f"longest saturation run {m['longest_saturation_run']}",
        f"nonce    : {report.raw.nonce}, fraction in window {_fmt(m['nonce_fraction'], 3)}",
        f"payload  : {len(report.raw.payload)} bytes, sha256 {report.payload_sha256[:12]}...",
    ]
    lines.append(format_verdict(report.qc))
    if report.raw_path is not None:
        lines.append(f"saved    : {report.raw_path.name} (+ .json) in {report.raw_path.parent}")
    return lines


def _build_source(
    args: argparse.Namespace, settings: Settings, clock: Clock, previous_nonce: int | None
) -> tuple[Esp32Source, Esp32Transport]:
    nonces = NonceAllocator(previous=previous_nonce)
    if args.fake:
        transport: Esp32Transport = FakeEsp32Transport(clock=clock)
        config = Esp32Config(host="fake")
    else:
        host = args.host or settings.esp32_host
        if not host:
            raise ConfigError(
                "ESP32 host is not configured. Set IL_ESP32_HOST in .env.local "
                "(copy .env.example) or pass --host."
            )
        config = Esp32Config(
            host=host, udp_port=settings.esp32_udp_port, tcp_port=settings.esp32_tcp_port
        )
        transport = SocketTransport(config.host, config.udp_port, config.tcp_port)
    return Esp32Source(config, transport, clock, nonces), transport


async def _run(
    args: argparse.Namespace, settings: Settings, seconds: float, count: int, pause: float
) -> int:
    clock: Clock = VirtualClock() if args.fake else SystemClock()
    out_dir = (
        Path(args.out)
        if args.out
        else settings.data_dir / ("device-fake" if args.fake else "validation")
    )
    prev_hash, prev_nonce = load_previous(out_dir)
    source, transport = _build_source(args, settings, clock, prev_nonce)
    spec = CaptureSpec.from_seconds(seconds)

    banner = "FAKE TRANSPORT (not the physical device)" if args.fake else "REAL ESP32"
    print(f"== Intuition Lab device check: {banner} ==")
    exit_code = EXIT_OK
    try:
        info = await source.open()
        for index in range(count):
            if count > 1:
                print(f"-- capture {index + 1} of {count} --")
            raw = await source.acquire(spec)
            parsed, qc, sha = evaluate_capture(raw, spec, prev_hash)
            report = CaptureReport(
                raw=raw,
                parsed=parsed,
                qc=qc,
                payload_sha256=sha,
                provenance=info.provenance,
                transport_kind=transport.kind,
                spec=spec,
                raw_path=None,
                meta_path=None,
            )
            raw_path, meta_path = save_capture(out_dir, clock, report, prev_hash)
            report = replace(report, raw_path=raw_path, meta_path=meta_path)
            for line in format_report(report):
                print(line)
            if qc.verdict != "pass":
                exit_code = EXIT_QC_FAIL
            prev_hash = sha
            if index < count - 1:
                await clock.sleep(pause)
    except DeviceError as exc:
        print(f"DEVICE ERROR ({exc.kind}): {exc.message}")
        if exc.hint:
            print(f"hint: {exc.hint}")
        exit_code = EXIT_DEVICE_ERROR
    finally:
        await source.close()
    return exit_code


def _settings_from(args: argparse.Namespace) -> Settings:
    env_file = Path(args.env_file) if args.env_file else None
    return load_settings(env_file=env_file)


def _command(args: argparse.Namespace, seconds: float, count: int, pause: float) -> int:
    try:
        settings = _settings_from(args)
        return asyncio.run(_run(args, settings, seconds, count, pause))
    except ConfigError as exc:
        print(f"CONFIG ERROR: {exc}")
        return EXIT_CONFIG_ERROR


def cmd_self_test(args: argparse.Namespace) -> int:
    return _command(args, seconds=args.seconds, count=1, pause=0.0)


def cmd_capture(args: argparse.Namespace) -> int:
    return _command(args, seconds=args.seconds, count=args.count, pause=args.pause)


def cmd_reprocess(args: argparse.Namespace) -> int:
    settings = _settings_from(args)
    folder = Path(args.folder) if args.folder else settings.data_dir / "validation"
    out = Path(args.out) if args.out else settings.data_dir / "validation-reprocessed"
    results = reprocess_folder(folder, out)
    if not results:
        print(f"no captures found in {folder}")
        return 1
    print(f"Re-processed {len(results)} capture(s) with QC {QC_VERSION} (provisional).")
    print(f"{'file':<34} {'original':<18} {'now':<6} {'reasons / warnings'}")
    for r in results:
        if "error" in r:
            print(f"{r['file']!s:<34} ERROR: {r['error']}")
            continue
        old = r["original_qc"]
        new = r["reprocessed_qc"]
        assert isinstance(old, dict) and isinstance(new, dict)
        notes = [*new["reasons"], *(f"warn:{w}" for w in new["warnings"])]
        old_text = f"{old['verdict']} {','.join(old['reasons'] or [])}"
        print(f"{r['file']!s:<34} {old_text:<18} {new['verdict']:<6} {' '.join(notes) or '-'}")
    print(f"written: {out} (original files unchanged)")
    return 0


def cmd_analyze(args: argparse.Namespace) -> int:
    settings = _settings_from(args)
    folder = Path(args.folder) if args.folder else settings.data_dir / "validation"
    series = []
    for capture in load_captures(folder):
        if capture.meta.get("provenance") != "esp32" and not args.include_simulated:
            continue
        series.append([row.value for row in parse_payload(capture.payload).rows])
    if not series:
        print(f"no esp32 captures found in {folder}")
        return 1
    analysis = analyze_bits(series)
    assessment = assess_bits(analysis)
    print(f"captures: {len(series)}")
    print("MEASURED (supported by these data):")
    for line in assessment["measured"]:
        print(f"  - {line}")
    print("HYPOTHESES (not established):")
    for line in assessment["hypotheses"]:
        print(f"  - {line}")
    if args.out:
        Path(args.out).parent.mkdir(parents=True, exist_ok=True)
        Path(args.out).write_text(
            json.dumps({**analysis.to_dict(), **assessment}, indent=2), encoding="utf-8"
        )
        print(f"written: {args.out}")
    return 0


async def _run_reaction(args: argparse.Namespace, settings: Settings) -> int:
    clock: Clock = VirtualClock() if args.fake else SystemClock()
    source, transport = _build_source(args, settings, clock, None)
    plan = default_reaction_plan(segment_s=args.segment_seconds)
    stamp = clock.utc_iso().replace("-", "").replace(":", "").replace(".", "")
    base = Path(args.out) if args.out else settings.data_dir / "validation"
    out = base / f"reaction-{'fake-' if args.fake else ''}{stamp}"
    print(f"== Sensor reaction check ({'FAKE TRANSPORT' if args.fake else 'REAL ESP32'}) ==")
    print("Not an experiment. Electrodes attached, hand resting, follow the beeps.")
    try:
        info = await source.open()
        segments = await record_reaction(
            source.acquire, clock, plan, beep=(lambda _p: None) if args.silent else beep_cue
        )
    except DeviceError as exc:
        print(f"DEVICE ERROR ({exc.kind}): {exc.message}")
        return EXIT_DEVICE_ERROR
    finally:
        await source.close()

    out.mkdir(parents=True, exist_ok=True)
    prev_hash: str | None = None
    entries = []
    for seg in segments:
        raw = seg["raw"]
        assert isinstance(raw, RawCapture)
        spec = CaptureSpec.from_seconds(args.segment_seconds)
        parsed, qc, sha = evaluate_capture(raw, spec, prev_hash)
        stem = f"seg{int(str(seg['segment'])):02d}_{seg['phase']}_n{raw.nonce}"
        (out / f"{stem}.raw").write_bytes(raw.payload)
        entry = {
            "segment": seg["segment"],
            "phase": seg["phase"],
            "file": f"{stem}.raw",
            "payload_sha256": sha,
            "prev_payload_sha256": prev_hash,
            "nonce": raw.nonce,
            "run_id": raw.run_id,
            "t_start_mono_ns": raw.t_start_mono_ns,
            "t_stop_mono_ns": raw.t_stop_mono_ns,
            "cue_mono_ns": seg["cue_mono_ns"],
            "spec": {"n_samples": spec.n_samples, "rate_hz": spec.rate_hz,
                     "window_s": spec.window_s},
            "source_meta": raw.source_meta,
            "qc": qc.to_dict(),
        }
        (out / f"{stem}.json").write_text(json.dumps(entry, indent=2), encoding="utf-8")
        entries.append(entry)
        prev_hash = sha
        print(f"segment {seg['segment']:>2} {seg['phase']:<8} rows {len(parsed.rows):>3}  "
              + format_verdict(qc).replace("QC       : ", ""))

    reaction = analyze_reaction(segments)
    session = {
        "schema": 1,
        "kind": "sensor_reaction_check",
        "label": "not an experiment",
        "software": __version__,
        "provenance": info.provenance,
        "transport": transport.kind,
        "clock": clock.kind,
        "created_utc": clock.utc_iso(),
        "plan": [{"phase": s.phase, "seconds": s.seconds, "cue_at_s": s.cue_at_s} for s in plan],
        "segments": entries,
        "analysis": reaction,
    }
    (out / "session.json").write_text(json.dumps(session, indent=2), encoding="utf-8")
    title = "Sensor reaction check: rest - deep breath - recovery " + (
        "(FAKE TRANSPORT - simulated)" if args.fake else "(real ESP32)"
    )
    (out / "plot.svg").write_text(render_svg(segments, title), encoding="utf-8")
    print(f"rest range {reaction['rest_range']} counts, rest sd {reaction['rest_sd']}")
    for resp in reaction["responses"]:  # type: ignore[attr-defined]
        print(f"breath cue in segment {resp.get('segment')}: {resp}")
    print(f"saved: {out} (session.json, plot.svg, raw segments)")
    return EXIT_OK


def cmd_reaction(args: argparse.Namespace) -> int:
    try:
        settings = _settings_from(args)
        return asyncio.run(_run_reaction(args, settings))
    except ConfigError as exc:
        print(f"CONFIG ERROR: {exc}")
        return EXIT_CONFIG_ERROR


def _tract_dir(args: argparse.Namespace, settings: Settings) -> Path:
    base = Path(args.out) if args.out else settings.data_dir / "validation"
    return base / f"tract-{args.session}"


async def _run_tract_stage(args: argparse.Namespace, settings: Settings) -> int:
    clock: Clock = VirtualClock() if args.fake else SystemClock()
    session_dir = _tract_dir(args, settings)
    session_dir.mkdir(parents=True, exist_ok=True)
    _, prev_nonce = tract.last_capture(session_dir)
    source, transport = _build_source(args, settings, clock, prev_nonce)
    name, description = tract.STAGES[args.stage]
    print(f"== Stage {args.stage}: {description} "
          f"({'FAKE TRANSPORT' if args.fake else 'REAL ESP32'}) ==")
    if args.settle_seconds > 0:
        # Movement (including typing the confirmation) causes a transient lasting tens of
        # seconds. The settling period is recorded separately and excluded from statistics.
        print(f"settling: {args.settle_seconds:g} s recorded separately (excluded), keep still")
    beep = (lambda _p: None) if (args.silent or args.fake) else beep_cue

    async def start_cue() -> None:
        print(">>> stage recording starts now (3 short beeps) <<<")
        await asyncio.to_thread(beep, [(880, 150), (880, 150), (880, 150)])

    async def end_cue() -> None:
        print(">>> stage recording finished (long beep) <<<")
        await asyncio.to_thread(beep, [(660, 700)])

    try:
        info = await source.open()
        summary = await tract.record_stage(
            source, clock, session_dir, args.stage, captures=args.captures,
            capture_s=args.capture_seconds, provenance=info.provenance,
            transport=transport.kind, settle_s=args.settle_seconds,
            before_recording=start_cue, after_recording=end_cue,
        )
    except DeviceError as exc:
        print(f"DEVICE ERROR ({exc.kind}): {exc.message}")
        return EXIT_DEVICE_ERROR
    except FileExistsError as exc:
        print(f"ERROR: {exc}")
        return EXIT_CONFIG_ERROR
    finally:
        await source.close()
    for cap in summary["per_capture"]:
        print(f"capture {cap['capture']}: rows {cap['rows']}, rate "
              f"{_fmt(cap['effective_rate_hz'], 1)} Hz, nonce {_fmt(cap['nonce_fraction'], 3)}, "
              f"min {cap['min']}, max {cap['max']}")
    print(f"stage: n={summary['samples']} min {summary['min']} max {summary['max']} "
          f"mean {summary['mean']} sd {summary['sd']} repeat fraction "
          f"{summary['repeat_fraction']} at-4095 {summary['fraction_at_4095']}")
    print(f"gaps between captures (s): {summary['gaps_between_captures_s']}")
    print("transport problems: " + ("; ".join(summary["transport_problems"]) or "none"))
    print(f"saved: {session_dir / f'stage{args.stage}_{name}'}")
    return EXIT_OK


def cmd_tract(args: argparse.Namespace) -> int:
    try:
        return asyncio.run(_run_tract_stage(args, _settings_from(args)))
    except ConfigError as exc:
        print(f"CONFIG ERROR: {exc}")
        return EXIT_CONFIG_ERROR


def cmd_tract_report(args: argparse.Namespace) -> int:
    settings = _settings_from(args)
    session_dir = _tract_dir(args, settings)
    summaries = {}
    for stage, (name, _) in tract.STAGES.items():
        path = session_dir / f"stage{stage}_{name}" / "stage_summary.json"
        if path.is_file():
            summaries[stage] = json.loads(path.read_text(encoding="utf-8"))
    if not summaries:
        print(f"no stages found in {session_dir}")
        return 1
    (session_dir / "comparison.svg").write_text(tract.render_comparison_svg(session_dir),
                                                encoding="utf-8")
    assessment = tract.assess(summaries)
    report = {"session": args.session, "stages": summaries, "assessment": assessment}
    (session_dir / "report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(f"{'stage':<24} {'n':>5} {'min':>5} {'max':>5} {'mean':>8} {'sd':>7} "
          f"{'repeat':>7} {'@4095':>6}")
    for _stage, s in sorted(summaries.items()):
        print(f"{s['stage_name']:<24} {s['samples']:>5} {s['min']:>5} {s['max']:>5} "
              f"{s['mean']:>8} {s['sd']!s:>7} {s['repeat_fraction']!s:>7} "
              f"{s['fraction_at_4095']!s:>6}")
    for line in assessment["findings"]:
        print(f"- {line}")
    print("transport problems: " + ("; ".join(assessment["transport_problems"]) or "none"))
    print(f"verdict (descriptive): {assessment['verdict']}")
    print(f"saved: {session_dir} (report.json, comparison.svg)")
    return 0


def add_device_parser(subparsers: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    device = subparsers.add_parser("device", help="check the ESP32 and save raw captures")
    sub = device.add_subparsers(dest="device_command", required=True)

    def common(p: argparse.ArgumentParser) -> None:
        p.add_argument("--host", help="ESP32 address (default: IL_ESP32_HOST)")
        p.add_argument("--env-file", help="path of an env file (default: <project>/.env.local)")
        p.add_argument("--out", help="output directory for raw captures")
        p.add_argument(
            "--fake",
            action="store_true",
            help="use the in-process fake (no hardware; output is NOT real data)",
        )

    st = sub.add_parser("self-test", help="one short capture with diagnostics")
    common(st)
    st.add_argument("--seconds", type=float, default=1.0, help="capture length (default 1.0)")
    st.set_defaults(func=cmd_self_test)

    cap = sub.add_parser("capture", help="one or more captures saved as raw files")
    common(cap)
    cap.add_argument("--seconds", type=float, default=6.0, help="capture length (default 6.0)")
    cap.add_argument("--count", type=int, default=1, help="number of captures")
    cap.add_argument("--pause", type=float, default=3.0, help="seconds between captures")
    cap.set_defaults(func=cmd_capture)

    rep = sub.add_parser("reprocess", help="re-run QC on stored captures (originals unchanged)")
    rep.add_argument("--folder", help="capture folder (default: data/validation)")
    rep.add_argument("--out", help="output folder (default: data/validation-reprocessed)")
    rep.add_argument("--env-file", help="path of an env file")
    rep.set_defaults(func=cmd_reprocess)

    ana = sub.add_parser("analyze", help="12-bit distribution and step analysis of captures")
    ana.add_argument("--folder", help="capture folder (default: data/validation)")
    ana.add_argument("--out", help="write the analysis as JSON")
    ana.add_argument("--env-file", help="path of an env file")
    ana.add_argument("--include-simulated", action="store_true", help="also fake-transport data")
    ana.set_defaults(func=cmd_analyze)

    rea = sub.add_parser("reaction", help="sensor check: rest, deep breath, recovery")
    common(rea)
    rea.add_argument("--segment-seconds", type=float, default=10.0, help="segment length")
    rea.add_argument("--silent", action="store_true", help="no audible cues")
    rea.set_defaults(func=cmd_reaction)

    tr = sub.add_parser("tract", help="record one stage of the three-stage chain check")
    common(tr)
    tr.add_argument("--session", required=True, help="session name (folder tract-<name>)")
    tr.add_argument("--stage", type=int, choices=sorted(tract.STAGES), required=True)
    tr.add_argument("--captures", type=int, default=3, help="captures per stage (default 3)")
    tr.add_argument("--capture-seconds", type=float, default=10.0, help="seconds per capture")
    tr.add_argument("--settle-seconds", type=float, default=0.0,
                    help="record a settling period first (excluded from statistics)")
    tr.add_argument("--silent", action="store_true", help="no audible cues")
    tr.set_defaults(func=cmd_tract)

    trr = sub.add_parser("tract-report", help="compare the recorded stages")
    trr.add_argument("--session", required=True)
    trr.add_argument("--out", help="base folder (default: data/validation)")
    trr.add_argument("--env-file", help="path of an env file")
    trr.set_defaults(func=cmd_tract_report)
