"""Local Laboratory web application (FastAPI). Binds to 127.0.0.1 only.

Sections: Laboratory (record GSR), Experiment (automatic series), Research (history and
statistics), AI Studio (train, activate, freeze). The trial order capture -> predict -> commit ->
draw -> reveal is enforced by `engine.runner` and the database triggers. Measurement parameters
come from the working protocol `protocol.PROTOCOL` (eda-p1).
"""

from __future__ import annotations

import asyncio
import json
import re
import secrets
from contextlib import asynccontextmanager
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Literal

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from .. import keno, lotto
from ..ai.model import LinearPredictor, constant_artifact, contributions, features_version
from ..ai.training import TrainingRow, train
from ..bootstrap import SignalEvaluator
from ..config import Settings, update_env_file
from ..core.canonical import H, canonical
from ..core.clock import SystemClock
from ..core.errors import DeviceError
from ..core.hashing import sha256_hex
from ..core.types import CaptureSpec, ClockSample, TrialState
from ..device_cli import CaptureReport, evaluate_capture, save_capture
from ..devices.esp32.adapter import Esp32Source
from ..devices.esp32.config import Esp32Config
from ..devices.esp32.fake import FakeEsp32Transport
from ..devices.esp32.transport import Esp32Transport, SocketTransport
from ..engine.recovery import recover
from ..engine.runner import TrialRunner
from ..protocol import (
    BASELINE_N,
    FEATURES_VERSION,
    ITI_MAX_S,
    ITI_MIN_S,
    POST_CAPTURE_S,
    PROTOCOL,
    RATE_HZ,
    REVEAL_DISPLAY_S,
    WINDOW_N,
    WINDOW_S,
)
from ..research.stats import binom_two_sided_p, summarize
from ..rng.generator import CsprngGenerator, jitter_seconds
from ..signal.eda import counts_to_ns
from ..signal.payload import parse_payload
from ..signal.quality import QcParams
from ..storage import models as registry
from ..storage.chain import GLOBAL_SCOPE, append_event
from ..storage.db import Database
from ..storage.trials import StoreError, TrialStore
from ..validation import beep_cue
from ..version import __version__
from .awake import keep_awake

SourceKind = Literal["esp32", "simulated"]
PARTICIPANT = "P-01"
PROTOCOL_ID = str(PROTOCOL["id"])
PROTOCOL_SHA = H(PROTOCOL)
CONFIRMATORY_TARGET = int(PROTOCOL["confirmatory"]["target_revealed"])
CONFIRMATORY_MAX_ATTEMPTS = int(PROTOCOL["confirmatory"]["max_attempts"])
CUE_START = [(880, 150), (880, 150), (880, 150)]
CUE_END = [(660, 700)]
RED_VARIANTS = int(PROTOCOL["stimuli"]["red_variants"])
PROBE_MIN_US = float(PROTOCOL["probe"]["responsive_min_rise_us"])


def _stimulus(n: int, outcome: str) -> dict[str, Any]:
    """Screen instruction; the RED variant is drawn here, i.e. after the outcome (CSPRNG)."""
    variant = secrets.randbelow(RED_VARIANTS) if outcome == "RED" else 0
    return {"id": secrets.token_hex(6), "n": n, "outcome": outcome, "variant": variant}


def _response_peak(values_us: list[float]) -> float:
    """Largest rise 1-6 s after onset relative to the level at onset, µS (descriptive)."""
    onset = values_us[0] if values_us else 0.0
    window = values_us[RATE_HZ:RATE_HZ * 6]
    return round(max(window) - onset, 3) if window else 0.0


@dataclass
class SeriesState:
    """What the participant screen shows. Results are hidden until the end in blind mode."""

    running: bool = False
    session_id: str | None = None
    phase: str = "idle"  # idle|stabilizing|waiting|capturing|showing|finished|stopped|error
    n: int = 0
    attempts: int = 0
    revealed: int = 0
    seconds_left: float = 0.0
    message: str = ""
    stimulus: dict[str, Any] | None = None  # {"n": trial number, "outcome": RED|BLACK}
    stimulus_s: float = 2.0
    results: list[dict[str, Any]] = field(default_factory=list)
    stabilization_us: list[float] = field(default_factory=list)
    test_segments: list[dict[str, Any]] = field(default_factory=list)
    probe: dict[str, Any] | None = None  # responsiveness check at the start of the sitting
    lotto: dict[str, Any] | None = None  # committed lotto session (tickets, hash)
    stop_requested: bool = False


@dataclass
class Lab:
    settings: Settings
    source_kind: SourceKind
    db: Database
    store: TrialStore
    clock: SystemClock
    source: Esp32Source
    lock: asyncio.Lock = field(default_factory=asyncio.Lock)
    last_reveal_mono: int | None = None
    last_lab_hash: str | None = None
    series: SeriesState = field(default_factory=SeriesState)
    task: asyncio.Task[None] | None = None
    host: str | None = None
    time_scale: float = 1.0  # < 1 only for the simulated source (technical demonstration)

    def waits(self, seconds: float) -> float:
        return seconds * (self.time_scale if self.source_kind == "simulated" else 1.0)

    def sample(self) -> ClockSample:
        return ClockSample(self.clock.utc_iso(), self.clock.mono_ns(), self.clock.run_id)

    @property
    def provenance(self) -> str:
        return self.source.provenance


def _ensure_protocol(lab: Lab) -> None:
    """Store the working protocol; refuse to start if a locked protocol was changed in code."""
    row = lab.db.conn.execute("SELECT sha256, locked_seq FROM protocols WHERE id = ?",
                              (PROTOCOL_ID,)).fetchone()
    with lab.db.transaction() as tx:
        if row is None:
            append_event(tx, scope=GLOBAL_SCOPE, session_id=None, trial_id=None,
                         type_="PROTOCOL_REGISTERED",
                         payload={"protocol": PROTOCOL_ID, "sha256": PROTOCOL_SHA},
                         sample=lab.sample())
            tx.execute("INSERT INTO protocols (id, version, json, sha256) VALUES (?,?,?,?)",
                       (PROTOCOL_ID, PROTOCOL_ID, canonical(PROTOCOL), PROTOCOL_SHA))
        elif row["sha256"] != PROTOCOL_SHA:
            if row["locked_seq"] is not None:
                raise SystemExit("protocol eda-p1 is locked but the code changed its values")
            append_event(tx, scope=GLOBAL_SCOPE, session_id=None, trial_id=None,
                         type_="PROTOCOL_UPDATED",
                         payload={"protocol": PROTOCOL_ID, "sha256": PROTOCOL_SHA},
                         sample=lab.sample())
            tx.execute("UPDATE protocols SET json = ?, sha256 = ? WHERE id = ?",
                       (canonical(PROTOCOL), PROTOCOL_SHA, PROTOCOL_ID))


def make_source(kind: SourceKind, host: str | None, udp_port: int, tcp_port: int,
                clock: SystemClock) -> Esp32Source:
    transport: Esp32Transport
    if kind == "esp32":
        if not host:
            raise ValueError("ESP32 address is not set")
        cfg = Esp32Config(host=host, udp_port=udp_port, tcp_port=tcp_port)
        transport = SocketTransport(cfg.host, cfg.udp_port, cfg.tcp_port)
    else:
        cfg = Esp32Config(host="fake")
        transport = FakeEsp32Transport(clock=clock)
    return Esp32Source(cfg, transport, clock)


def build_lab(settings: Settings, source_kind: SourceKind, time_scale: float = 1.0) -> Lab:
    clock = SystemClock()
    db = Database.open(settings.data_dir / "research.db")
    store = TrialStore(db)
    if source_kind == "esp32" and not settings.esp32_host:
        source_kind = "simulated"  # no address yet: start in simulation, connect from the UI
    source = make_source(source_kind, settings.esp32_host, settings.esp32_udp_port,
                         settings.esp32_tcp_port, clock)
    lab = Lab(settings, source_kind, db, store, clock, source, host=settings.esp32_host,
              time_scale=time_scale)
    store.register_run(lab.sample(), __version__, "system")
    recover(store, lab.sample())
    store.ensure_participant(lab.sample(), PARTICIPANT)
    _ensure_protocol(lab)
    active = registry.active_model_id(db)
    if active is None or features_version(
            registry.get_model(db, active)["artifact"]) != FEATURES_VERSION:
        baseline = registry.add_model(db, lab.sample(), constant_artifact(FEATURES_VERSION))
        registry.set_active(db, baseline)
    return lab


class RecordIn(BaseModel):
    seconds: float = 30.0  # total; recorded as consecutive <= 10 s captures with gaps
    delay_s: float = 60.0  # hands-off settling time before recording starts


class Conditions(BaseModel):
    room_temp_c: str = ""
    hand: str = "left"
    fingers: str = "index + middle, medial phalanges"
    electrodes_attached_utc: str = ""
    notes: str = Field(default="", max_length=200)


class SessionIn(BaseModel):
    phase: Literal["training", "confirmatory", "validation"] = "training"
    conditions: Conditions = Conditions()


class DeviceIn(BaseModel):
    source: SourceKind
    host: str | None = Field(default=None, max_length=64)


HOST_RE = re.compile(r"[A-Za-z0-9.\-]{1,64}")


class LottoIn(BaseModel):
    draw_date: str = Field(pattern=r"^\d{4}-\d{2}-\d{2}$")
    stabilize_s: float = Field(default=300, ge=0, le=1800)
    test: bool = False  # 3 numbers + 2 Superzahl digits, nothing committed
    irritants: bool = False  # 6 irritants (1 in a test run) in their own captures


class KenoResultIn(BaseModel):
    numbers: list[int] = Field(min_length=20, max_length=20)


class LottoResultIn(BaseModel):
    numbers: list[int] = Field(min_length=6, max_length=6)
    superzahl: int = Field(ge=0, le=9)


class SeriesIn(BaseModel):
    session_id: str
    n: int = Field(default=int(PROTOCOL["block"]["trials"]), ge=1, le=130)
    stabilize_s: float = Field(default=float(PROTOCOL["stabilization"]["session_start_s"]),
                               ge=0, le=1800)
    debug: bool = False  # short timing; only for 'validation' sessions, never analysed


DEBUG_ITI_S = (10.0, 15.0)
DEBUG_DISPLAY_S = 2.0


def _samples(payload: bytes) -> list[int]:
    return [row.value for row in parse_payload(payload).rows]


def _cumulative(hits: list[bool]) -> list[float]:
    out, total = [], 0
    for i, h in enumerate(hits, start=1):
        total += h
        out.append(round(total / i, 4))
    return out


def _us(values: list[int]) -> list[float]:
    return [round(counts_to_ns(v) / 1000, 3) for v in values]


async def cue(pattern: list[tuple[int, int]]) -> None:
    await asyncio.to_thread(beep_cue, pattern)


def _evaluator() -> SignalEvaluator:
    return SignalEvaluator(QcParams(n_samples=WINDOW_N, nominal_rate_hz=RATE_HZ),
                           baseline_n=BASELINE_N)


def create_app(settings: Settings, source_kind: SourceKind = "esp32",
               static_dir: Path | None = None, time_scale: float = 1.0) -> FastAPI:
    holder: dict[str, Lab] = {}

    @asynccontextmanager
    async def lifespan(app: FastAPI):  # type: ignore[no-untyped-def]
        holder["lab"] = build_lab(settings, source_kind, time_scale)
        yield
        lb = holder["lab"]
        if lb.task is not None:
            lb.series.stop_requested = True
            lb.task.cancel()
        await lb.source.close()
        lb.db.close()

    app = FastAPI(title="Intuition Lab", version=__version__, lifespan=lifespan)

    def lab() -> Lab:
        return holder["lab"]

    @app.middleware("http")
    async def local_only(request: Request, call_next):  # type: ignore[no-untyped-def]
        # Simple protection against cross-site requests to the local API.
        if request.method != "GET" and request.headers.get("x-il-client") != "lab":
            return JSONResponse({"detail": "missing X-IL-Client header"}, status_code=403)
        return await call_next(request)

    def protocol_row() -> dict[str, Any]:
        row = lab().db.conn.execute("SELECT id, sha256, locked_seq FROM protocols WHERE id = ?",
                                    (PROTOCOL_ID,)).fetchone()
        return {"id": row["id"], "sha256": row["sha256"], "locked": row["locked_seq"] is not None,
                "values": PROTOCOL}

    # ------------------------------------------------------------------ status

    @app.get("/api/status")
    async def status() -> dict[str, Any]:
        lb = lab()
        active = registry.active_model_id(lb.db)
        return {
            "version": __version__,
            "source": lb.source_kind,
            "provenance": lb.provenance,
            "active_model": registry.get_model(lb.db, active) if active else None,
            "protocol": protocol_row(),
            "iti_s": [ITI_MIN_S, ITI_MAX_S],
            "window_s": WINDOW_S,
            "time_scale": lb.waits(1.0),
            "data_dir": str(lb.settings.data_dir),
        }

    # ------------------------------------------------------------------ device

    @app.get("/api/device")
    async def device() -> dict[str, Any]:
        lb = lab()
        return {"source": lb.source_kind, "provenance": lb.provenance, "host": lb.host,
                "udp_port": lb.settings.esp32_udp_port, "tcp_port": lb.settings.esp32_tcp_port,
                "busy": lb.lock.locked()}

    @app.post("/api/device/config")
    async def device_config(body: DeviceIn) -> dict[str, Any]:
        lb = lab()
        if lb.lock.locked() or lb.series.running:
            raise HTTPException(409, "the device is busy")
        host = (body.host or lb.host or "").strip() or None
        if body.source == "esp32" and (not host or not HOST_RE.fullmatch(host)):
            raise HTTPException(422, "enter the ESP32 address (IP or host name)")
        try:
            new_source = make_source(body.source, host, lb.settings.esp32_udp_port,
                                     lb.settings.esp32_tcp_port, lb.clock)
        except ValueError as exc:
            raise HTTPException(422, str(exc)) from exc
        await lb.source.close()
        lb.source, lb.source_kind = new_source, body.source
        if body.source == "esp32" and host and host != lb.host:
            update_env_file(lb.settings.project_root / ".env.local", "IL_ESP32_HOST", host)
            lb.host = host
        lb.last_lab_hash = None
        return await device()

    @app.post("/api/device/test")
    async def device_test() -> dict[str, Any]:
        """One 1 s capture: is data arriving, at what rate, with the right marker?"""
        lb = lab()
        if lb.lock.locked():
            raise HTTPException(409, "the device is busy")
        async with lb.lock:
            spec = CaptureSpec.from_seconds(1.0, RATE_HZ)
            try:
                raw = await lb.source.acquire(spec)
            except DeviceError as exc:
                return {"ok": False, "error": f"{exc.kind}: {exc.message}", "hint": exc.hint}
        parsed, qc, _ = evaluate_capture(raw, spec, None)
        m = qc.metrics
        values = _us(_samples(raw.payload))
        return {"ok": bool(parsed.rows) and not parsed.malformed_count, "rows": len(parsed.rows),
                "rate_hz": m["effective_rate_hz"], "nonce_fraction": m["nonce_fraction"],
                "malformed": parsed.malformed_count,
                "mean_us": sum(values) / len(values) if values else None,
                "contact": bool(values) and sum(values) / len(values) > 0.5,
                "provenance": lb.provenance}

    @app.post("/api/protocol/lock")
    async def lock_protocol() -> dict[str, Any]:
        lb = lab()
        with lb.db.transaction() as tx:
            row = tx.execute("SELECT locked_seq FROM protocols WHERE id = ?",
                             (PROTOCOL_ID,)).fetchone()
            if row["locked_seq"] is None:
                seq = append_event(tx, scope=GLOBAL_SCOPE, session_id=None, trial_id=None,
                                   type_="PROTOCOL_LOCKED",
                                   payload={"protocol": PROTOCOL_ID, "sha256": PROTOCOL_SHA},
                                   sample=lb.sample())
                tx.execute("UPDATE protocols SET locked_seq = ? WHERE id = ?",
                           (seq, PROTOCOL_ID))
        return protocol_row()

    # ------------------------------------------------------------------ Laboratory

    @app.post("/api/lab/record")
    async def record(body: RecordIn) -> dict[str, Any]:
        """Hands-off recording: wait `delay_s`, then consecutive captures (gaps preserved)."""
        lb = lab()
        total = max(1.0, min(300.0, body.seconds))
        if lb.lock.locked():
            raise HTTPException(409, "the device is busy")
        segments: list[dict[str, Any]] = []
        keep_awake(True)
        try:
            return await _record(lb, body, total, segments)
        finally:
            keep_awake(False)

    async def _record(lb: Lab, body: RecordIn, total: float,
                      segments: list[dict[str, Any]]) -> dict[str, Any]:
        async with lb.lock:
            await lb.clock.sleep(max(0.0, min(600.0, body.delay_s)))
            await cue(CUE_START)
            t0: int | None = None
            remaining = total
            folder = lb.settings.data_dir / "lab-recordings"
            while remaining > 0.5:
                seconds = min(10.0, remaining)
                spec = CaptureSpec.from_seconds(seconds, RATE_HZ)
                try:
                    raw = await lb.source.acquire(spec)
                except DeviceError as exc:
                    raise HTTPException(502, f"device error ({exc.kind}): {exc.message}") from exc
                parsed, qc, sha = evaluate_capture(raw, spec, lb.last_lab_hash)
                report = CaptureReport(raw, parsed, qc, sha, lb.provenance, lb.source_kind,
                                       spec, None, None)
                raw_path, _ = save_capture(folder, lb.clock, report, lb.last_lab_hash)
                lb.last_lab_hash = sha
                t0 = raw.t_start_mono_ns if t0 is None else t0
                samples = _samples(raw.payload)
                segments.append({
                    "t_offset_s": (raw.t_start_mono_ns - t0) / 1e9,
                    "samples": _us(samples),
                    "qc": qc.to_dict(),
                    "file": raw_path.name,
                })
                remaining -= seconds
            await cue(CUE_END)
        values = [v for s in segments for v in s["samples"]]
        return {
            "provenance": lb.provenance,
            "rate_hz": RATE_HZ,
            "unit": "uS (approx.)",
            "delay_s": body.delay_s,
            "segments": segments,
            "summary": {"n": len(values), "min": min(values) if values else None,
                        "max": max(values) if values else None,
                        "mean": sum(values) / len(values) if values else None},
        }

    # ------------------------------------------------------------------ Experiment

    @app.get("/api/sessions")
    async def sessions() -> list[dict[str, Any]]:
        rows = lab().db.conn.execute(
            "SELECT s.*, (SELECT COUNT(*) FROM trials t WHERE t.session_id = s.id) AS attempts, "
            "(SELECT COUNT(*) FROM trials t WHERE t.session_id = s.id AND t.state='REVEALED') "
            "AS revealed FROM sessions s ORDER BY started_seq DESC").fetchall()
        return [dict(r) for r in rows]

    @app.post("/api/sessions")
    async def create_session(body: SessionIn) -> dict[str, Any]:
        lb = lab()
        model_id = registry.active_model_id(lb.db)
        target = attempts = None
        if body.phase == "confirmatory":
            if lb.provenance != "esp32":
                raise HTTPException(409, "confirmatory sessions require the real ESP32")
            if not protocol_row()["locked"]:
                raise HTTPException(409, "lock the protocol before the confirmatory series")
            model = registry.get_model(lb.db, model_id) if model_id else None
            if model is None or model["status"] != "frozen":
                raise HTTPException(409, "confirmatory sessions require a frozen active model")
            target, attempts = CONFIRMATORY_TARGET, CONFIRMATORY_MAX_ATTEMPTS
        session_id = lb.store.create_session(
            lb.sample(), phase=body.phase, provenance=lb.provenance,  # type: ignore[arg-type]
            participant=PARTICIPANT,
            model_id=model_id if body.phase == "confirmatory" else None,
            protocol_id=PROTOCOL_ID, target_revealed=target, max_attempts=attempts)
        with lb.db.transaction() as tx:
            append_event(tx, scope=session_id, session_id=session_id, trial_id=None,
                         type_="SESSION_CONDITIONS", payload=body.conditions.model_dump(),
                         sample=lb.sample())
        return lb.store.session_row(session_id)

    def _check_session(session_id: str) -> dict[str, Any]:
        lb = lab()
        try:
            session = lb.store.session_row(session_id)
        except StoreError as exc:
            raise HTTPException(404, str(exc)) from exc
        if session["closed_seq"] is not None:
            raise HTTPException(409, "session is closed")
        if session["provenance"] != lb.provenance:
            raise HTTPException(409, "session data source differs from the current source")
        if session["protocol_id"] != PROTOCOL_ID:
            raise HTTPException(409, "session uses an older protocol; create a new session")
        return session

    def _model_for(session: dict[str, Any]) -> tuple[str, dict[str, Any]]:
        lb = lab()
        chosen = session["model_id"] if session["phase"] == "confirmatory" else \
            registry.active_model_id(lb.db)
        if not chosen:
            raise HTTPException(409, "no model available")
        model_id = str(chosen)
        model = registry.get_model(lb.db, model_id)
        if features_version(model["artifact"]) != FEATURES_VERSION:
            raise HTTPException(409, f"active model uses features "
                                     f"{features_version(model['artifact'])}, protocol needs "
                                     f"{FEATURES_VERSION}")
        return model_id, model["artifact"]

    async def _sleep(seconds: float, phase: str, message: str) -> bool:
        """Countdown that can be stopped; returns False if a stop was requested."""
        seconds = lab().waits(seconds)
        st = lab().series
        st.phase, st.message = phase, message
        end = lab().clock.mono_ns() + seconds * 1e9
        while True:
            left = (end - lab().clock.mono_ns()) / 1e9
            st.seconds_left = max(0.0, left)
            if left <= 0:
                return True
            if st.stop_requested:
                return False
            await asyncio.sleep(min(0.5, left))

    async def _stabilize(session_id: str, seconds: float) -> bool:
        """Recorded and saved, excluded from prediction and statistics."""
        lb = lab()
        st = lb.series
        st.phase, st.message = "stabilizing", "Electrode stabilization — keep both hands still"
        folder = lb.settings.data_dir / "stabilization" / session_id
        end = lb.clock.mono_ns() + lb.waits(seconds) * 1e9
        prev: str | None = None
        while not st.stop_requested:
            left = (end - lb.clock.mono_ns()) / 1e9
            st.seconds_left = max(0.0, left)
            if left <= 1.0:
                return True
            spec = CaptureSpec.from_seconds(min(10.0, left), RATE_HZ)
            raw = await lb.source.acquire(spec)
            parsed, qc, sha = evaluate_capture(raw, spec, prev)
            save_capture(folder, lb.clock, CaptureReport(raw, parsed, qc, sha, lb.provenance,
                                                         lb.source_kind, spec, None, None), prev)
            prev = sha
            st.stabilization_us = (st.stabilization_us + _us(_samples(raw.payload)))[-3000:]
        return False

    async def _record_post(session_id: str, trial_id: str, stimulus: dict[str, Any],
                           probe: bool = False) -> float | None:
        """Post-stimulus GSR (manipulation check). Saved as files; never used for prediction.

        Returns the response peak (µS) or None if the capture failed.
        """
        lb = lab()
        t_reveal = lb.last_reveal_mono
        spec = CaptureSpec.from_seconds(POST_CAPTURE_S, RATE_HZ)
        try:
            raw = await lb.source.acquire(spec)
        except DeviceError:
            return None  # the trial itself is complete; a missing response is only a gap
        folder = lb.settings.data_dir / "post-stimulus" / session_id
        folder.mkdir(parents=True, exist_ok=True)
        (folder / f"{trial_id}.raw").write_bytes(raw.payload)
        peak = _response_peak(_us(_samples(raw.payload)))
        meta = {"trial_id": None if probe else trial_id, "probe": probe,
                "outcome": stimulus["outcome"], "variant": stimulus["variant"],
                "response_peak_us": peak, "run_id": raw.run_id,
                "t_reveal_mono_ns": t_reveal, "t_start_mono_ns": raw.t_start_mono_ns,
                "t_stop_mono_ns": raw.t_stop_mono_ns, "nonce": raw.nonce,
                "payload_sha256": sha256_hex(raw.payload), "provenance": lb.provenance,
                "protocol": PROTOCOL_ID}
        (folder / f"{trial_id}.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
        return peak

    async def _probe(session_id: str, display_s: float) -> None:
        """RED responsiveness check after stabilization; not a trial, no prediction."""
        lb = lab()
        st = lb.series
        stim = _stimulus(0, "RED")
        lb.last_reveal_mono = lb.clock.mono_ns()  # the first trial waits a full ITI after it
        st.stimulus, st.stimulus_s = stim, display_s
        st.phase, st.message = "stimulus", "Responsiveness check — keep still"
        n = len(list((lb.settings.data_dir / "post-stimulus" / session_id).glob("probe-*.json")))
        peak = await _record_post(session_id, f"probe-{n + 1}", stim, probe=True)
        st.probe = {"variant": stim["variant"], "response_peak_us": peak,
                    "responsive": peak is not None and peak >= PROBE_MIN_US}

    async def _run_series(body: SeriesIn) -> None:
        lb = lab()
        st = lb.series
        iti_lo, iti_hi = DEBUG_ITI_S if body.debug else (ITI_MIN_S, ITI_MAX_S)
        display_s = DEBUG_DISPLAY_S if body.debug else REVEAL_DISPLAY_S
        keep_awake(True)  # the laptop must not sleep during a block
        try:
            async with lb.lock:
                if body.stabilize_s > 0 and not await _stabilize(body.session_id, body.stabilize_s):
                    st.phase = "stopped"
                    return
                await _probe(body.session_id, display_s)
                for index in range(body.n):
                    session = lb.store.session_row(body.session_id)
                    if session["closed_seq"] is not None:
                        break
                    if session["max_attempts"] and lb.store.attempts(body.session_id) >= \
                            session["max_attempts"]:
                        break
                    if index > 0 or lb.last_reveal_mono is not None:
                        # `since` is converted to protocol seconds so scaling stays consistent
                        since = 0.0 if lb.last_reveal_mono is None else \
                            (lb.clock.mono_ns() - lb.last_reveal_mono) / 1e9 / max(
                                lb.waits(1.0), 1e-9)
                        iti = jitter_seconds(iti_lo, iti_hi)
                        if not await _sleep(max(0.0, iti - since), "waiting",
                                            "Keep still. Next trial starts automatically."):
                            break
                    st.phase, st.message = "capturing", "Recording — keep still"
                    st.seconds_left = WINDOW_S
                    model_id, artifact = _model_for(session)
                    runner = TrialRunner(store=lb.store, source=lb.source,
                                         evaluator=_evaluator(),
                                         predictor=LinearPredictor(artifact),
                                         generator=CsprngGenerator(), clock=lb.clock,
                                         protocol_sha256=PROTOCOL_SHA)
                    result = await runner.run_trial(body.session_id, model_id,
                                                    CaptureSpec.from_seconds(WINDOW_S, RATE_HZ))
                    st.attempts += 1
                    entry: dict[str, Any] = {"trial_id": result.trial_id,
                                             "state": result.state.value,
                                             "reason": result.reason}
                    if result.state is TrialState.OUTCOME_GENERATED:
                        entry.update(await _reveal(result.trial_id))
                        entry["state"] = TrialState.REVEALED.value
                        st.revealed += 1
                        st.results.append(entry)
                        # One stimulus only (the random outcome); the screen shows it for
                        # `display_s` while the post-stimulus response is being recorded.
                        st.stimulus = _stimulus(st.attempts, entry["outcome"])
                        st.stimulus_s = display_s
                        st.phase, st.message = "stimulus", "Keep still"
                        st.seconds_left = 0.0
                        await _record_post(body.session_id, result.trial_id, st.stimulus)
                    else:
                        lb.last_reveal_mono = lb.clock.mono_ns()  # wait a full ITI after a void
                        st.results.append(entry)
                        st.message = f"Trial not counted ({result.reason}). Keep still."
                    st.phase = "waiting"
                    if st.stop_requested:
                        break
                st.phase = "stopped" if st.stop_requested else "finished"
                st.message = "Block finished — you may move now"
                await cue(CUE_END)
                # Training: one session per sitting, closed so it can be used for training.
                session = lb.store.session_row(body.session_id)
                if session["phase"] == "training" and session["closed_seq"] is None:
                    lb.store.close_session(lb.sample(), body.session_id, "sitting finished")
        except DeviceError as exc:
            st.phase, st.message = "error", f"device error ({exc.kind}): {exc.message}"
        except HTTPException as exc:
            st.phase, st.message = "error", str(exc.detail)
        except Exception as exc:  # report, never hide
            st.phase, st.message = "error", f"{type(exc).__name__}: {exc}"
        finally:
            keep_awake(False)
            st.running = False
            st.seconds_left = 0.0

    @app.post("/api/series")
    async def start_series(body: SeriesIn) -> dict[str, Any]:
        lb = lab()
        session = _check_session(body.session_id)
        if body.debug != (session["phase"] == "validation"):
            raise HTTPException(409, "debug runs use their own 'validation' session")
        _model_for(session)
        if lb.series.running or lb.lock.locked():
            raise HTTPException(409, "the device is busy")
        lb.series = SeriesState(running=True, session_id=body.session_id, n=body.n,
                                phase="starting")
        lb.task = asyncio.create_task(_run_series(body))
        return asdict(lb.series)

    @app.get("/api/series")
    async def series_status() -> dict[str, Any]:
        st = lab().series
        data = asdict(st)
        if st.running:  # predictions and hits stay hidden until the block ends
            data["results"] = [{"trial_id": r["trial_id"], "state": r["state"]}
                               for r in st.results]
        return data

    async def _run_stimulus_test(settle_s: float) -> None:
        """Fixed order RED, BLACK, RED (not an experiment): does the stimulus evoke a response?

        Continuous 10 s captures; each stimulus is shown at the start of a capture. Saved under
        lab-recordings/stimulus-test; no trials, no predictions, nothing enters any analysis.
        """
        lb = lab()
        st = lb.series
        keep_awake(True)
        plan = ["RED", "BLACK", "RED"]
        stamp = lb.clock.utc_iso().replace(":", "").replace("-", "")[:15]
        folder = lb.settings.data_dir / "lab-recordings" / f"stimulus-test-{stamp}"
        segments: list[dict[str, Any]] = []
        try:
            async with lb.lock:
                if not await _sleep(settle_s, "waiting", "Stimulus test — keep still"):
                    return
                t0: int | None = None
                prev: str | None = None
                for k, stim in enumerate(["", *[s for p in plan for s in (p, "", "")]]):
                    if st.stop_requested:
                        break
                    if stim:
                        st.stimulus = _stimulus(k, stim)
                        st.phase, st.message = "stimulus", "Keep still"
                    else:
                        st.phase, st.message = "waiting", "Stimulus test — keep still"
                    spec = CaptureSpec.from_seconds(10.0, RATE_HZ)
                    raw = await lb.source.acquire(spec)
                    parsed, qc, sha = evaluate_capture(raw, spec, prev)
                    report = CaptureReport(raw, parsed, qc, sha, lb.provenance, lb.source_kind,
                                           spec, None, None)
                    save_capture(folder, lb.clock, report, prev)
                    prev = sha
                    t0 = raw.t_start_mono_ns if t0 is None else t0
                    segments.append({"t_offset_s": (raw.t_start_mono_ns - t0) / 1e9,
                                     "samples": _us(_samples(raw.payload)), "stimulus": stim,
                                     "variant": st.stimulus["variant"] if stim and st.stimulus
                                     else None})
                    st.attempts += 1
                st.test_segments = segments
                st.phase = "stopped" if st.stop_requested else "finished"
                st.message = "Stimulus test finished — you may move now"
                await cue(CUE_END)
        except DeviceError as exc:
            st.phase, st.message = "error", f"device error ({exc.kind}): {exc.message}"
        except Exception as exc:  # report, never hide
            st.test_segments = segments
            st.phase, st.message = "error", f"{type(exc).__name__}: {exc}"
        finally:
            keep_awake(False)
            st.running = False
            st.seconds_left = 0.0

    # ------------------------------------------------------------------ Lotto 6aus49
    def _lotto_dir() -> Path:
        return lab().settings.data_dir / "lotto"

    def _lotto_load(lotto_id: str) -> dict[str, Any]:
        if not re.fullmatch(r"L-[0-9a-f]{12}", lotto_id):
            raise HTTPException(404, "unknown lotto session")
        path = _lotto_dir() / lotto_id / "session.json"
        if not path.is_file():
            raise HTTPException(404, "unknown lotto session")
        data: dict[str, Any] = json.loads(path.read_text(encoding="utf-8"))
        return data

    def _commit_event(type_: str, payload: dict[str, Any]) -> dict[str, Any]:
        lb = lab()
        sample = lb.sample()
        with lb.db.transaction() as tx:
            seq = append_event(tx, scope="lotto", session_id=None, trial_id=None, type_=type_,
                               payload=payload, sample=sample)
            row = tx.execute("SELECT event_hash, chain_hash FROM events WHERE seq = ?",
                             (seq,)).fetchone()
        return {"seq": seq, "utc": sample.utc, "event_hash": row["event_hash"],
                "chain_hash": row["chain_hash"]}

    async def _run_lotto(lotto_id: str, draw_date: str, stabilize_s: float,
                         test: bool = False, irritants_on: bool = False,
                         game: str = "lotto") -> None:
        """Stabilize, show the balls (6aus49: 59, KENO: 70), score, commit tickets/rankings.

        Test run: 5 balls, saved under lotto-test/, no tickets, no commitment.
        """
        lb = lab()
        st = lb.series
        folder = (lb.settings.data_dir / "lotto-test" / lotto_id) if test \
            else lb.settings.data_dir / game / lotto_id
        keep_awake(True)
        try:
            async with lb.lock:
                if stabilize_s > 0 and not await _stabilize(lotto_id, stabilize_s):
                    st.phase, st.message = "stopped", "Stopped — nothing committed"
                    return
                order = keno.items_order() if game == "keno" else lotto.items_order()
                if test and game == "keno":
                    order = order[:5]
                    st.n = len(order)
                elif test:
                    nums = [it for it in order if it["kind"] == "n"][:3]
                    digs = [it for it in order if it["kind"] == "s"][:2]
                    order = [it for it in order if it in nums or it in digs]
                    st.n = len(order)
                rises: list[float | None] = []
                changes: list[float | None] = []
                onset_idx: list[int] = []
                irritants: list[dict[str, Any]] = []
                raw_hashes: list[str] = []
                prev: str | None = None
                spec = CaptureSpec.from_seconds(2 * lotto.ITEM_S, RATE_HZ)
                n_irr = (1 if test else lotto.IRRITANTS) if irritants_on else 0
                plan = lotto.paced_slots(order, n_irr)
                pre: list[float | None] = []  # level trend in the 10 s "relax" capture
                pending_pre: float | None = None
                timeline: list[tuple[str, list[float], int]] = []  # (kind, µS, onset)
                shown = 0
                for slot in plan:
                    if st.stop_requested:
                        st.phase, st.message = "stopped", "Stopped — nothing committed"
                        return
                    st.phase, st.message = "stimulus", "Just look. Keep still."
                    onsets: list[int] = []
                    task = asyncio.create_task(lb.source.acquire(spec))
                    for j, item in enumerate(slot):
                        if j:
                            await asyncio.sleep(lotto.ITEM_S)
                        if item["kind"] == "x":
                            st.stimulus = {"id": secrets.token_hex(6), "n": -1,
                                           "outcome": "IRRITANT", "variant": item["value"]}
                        elif item["kind"] == "r":
                            st.stimulus = {"id": secrets.token_hex(6), "n": -2,
                                           "outcome": "RELAX", "variant": 0}
                        else:
                            shown += 1
                            st.attempts = shown
                            st.stimulus = {"id": secrets.token_hex(6), "n": shown,
                                           "outcome": "ITEM", "variant": 0,
                                           "kind": item["kind"], "text": str(item["value"])}
                        onsets.append(lb.clock.mono_ns())
                    st.attempts = shown
                    raw = await task
                    parsed, qc, sha = evaluate_capture(raw, spec, prev)
                    save_capture(folder, lb.clock, CaptureReport(
                        raw, parsed, qc, sha, lb.provenance, lb.source_kind, spec, None, None),
                        prev)
                    prev = sha
                    raw_hashes.append(sha256_hex(raw.payload))
                    values = _us(_samples(raw.payload))
                    if slot:
                        o0 = max(0, round((onsets[0] - raw.t_start_mono_ns) / 1e9 * RATE_HZ))
                        timeline.append((slot[0]["kind"], values, o0))
                    for item, t in zip(slot, onsets, strict=True):
                        idx = max(0, round((t - raw.t_start_mono_ns) / 1e9 * RATE_HZ))
                        rise = lotto.response_score(values, idx, RATE_HZ)
                        change = lotto.level_change(values, idx, RATE_HZ)
                        if item["kind"] == "x":
                            irritants.append({"variant": item["value"], "rise": rise,
                                              "change": change, "onset_idx": idx})
                        elif item["kind"] == "r":
                            pending_pre = lotto.window_trend(values, RATE_HZ)
                        else:
                            pre.append(pending_pre)
                            pending_pre = None
                            onset_idx.append(idx)
                            rises.append(rise)
                            changes.append(change)
                scores = lotto.detrended(changes)
                if test:
                    st.lotto = {"test": True, "irritants": irritants, "items": [
                        {**it, "score": s, "rise": r}
                        for it, s, r in zip(order, scores, rises, strict=True)]}
                    (folder / "test.json").write_text(json.dumps(st.lotto, indent=2),
                                                      encoding="utf-8")
                    st.phase, st.message = "finished", "Test finished — you may move now"
                    await cue(CUE_END)
                    return
                tk = lotto.tickets(order, scores, rises)
                step = lotto.recording_step([v for _, v, _ in timeline[:20]])
                delayed: list[dict[str, Any]] = []
                for i, (kind, values, o0) in enumerate(timeline):
                    if kind in ("n", "s"):
                        nxt = timeline[i + 1] if i + 1 < len(timeline) else None
                        prv = timeline[i - 1] if i > 0 else None
                        after = nxt[1] if nxt and nxt[0] == "r" else None
                        before = prv[1] if prv and prv[0] == "r" else None
                        delayed.append(lotto.delayed_features(values, o0, after, step, before))
                if game == "keno":
                    rk = keno.rankings(order, scores, rises, delayed)
                    ksession = {"id": lotto_id, "game": "keno", "draw_date": draw_date,
                                "provenance": lb.provenance, "protocol": keno.KENO_PROTOCOL,
                                "protocol_sha256": H(keno.KENO_PROTOCOL), "order": order,
                                "rankings": rk, "scores": scores, "rises": rises,
                                "changes": changes, "onset_idx": onset_idx, "pre_trend": pre,
                                "delayed": delayed, "recording_step_us": step,
                                "raw_sha256": raw_hashes,
                                "explicit_rises": sum(1 for r in rises if r is not None and
                                                      r >= lotto.EXPLICIT_RISE_US)}
                    k_sha = sha256_hex(json.dumps(ksession, sort_keys=True,
                                                  separators=(",", ":")).encode("utf-8"))
                    ksession["commit"] = _commit_event("keno_committed", {
                        "keno": lotto_id, "draw_date": draw_date, "session_sha256": k_sha,
                        "protocol": keno.KENO_PROTOCOL["id"],
                        "protocol_sha256": H(keno.KENO_PROTOCOL), "rankings": rk})
                    (folder / "session.json").write_text(json.dumps(ksession, indent=2),
                                                         encoding="utf-8")
                    st.lotto = ksession
                    st.phase, st.message = "finished", "Rankings committed — you may move now"
                    await cue(CUE_END)
                    return
                tk_delayed, delayed_ties = lotto.delayed_tickets(order, delayed)
                tk.update(tk_delayed)
                session = {"id": lotto_id, "draw_date": draw_date, "provenance": lb.provenance,
                           "protocol": lotto.LOTTO_PROTOCOL,
                           "protocol_sha256": H(lotto.LOTTO_PROTOCOL),
                           "order": order, "scores": scores, "rises": rises,
                           "changes": changes, "onset_idx": onset_idx, "tickets": tk,
                           "irritants": irritants, "pre_trend": pre,
                           "pacing": "10 s relax capture, then the ball at the start of a 10 s "
                                     "capture",
                           "slots": [[f"{it['kind']}{it['value']}" for it in s] for s in plan],
                           "ties": {**lotto.tie_report(order, scores, rises, tk),
                                    **delayed_ties},
                           "delayed": delayed, "recording_step_us": step,
                           "raw_sha256": raw_hashes, "item_s": lotto.ITEM_S,
                           "score": "level change 1.5-4.5 s vs 0-0.5 s minus session median, "
                                    "µS; rise = trough-to-peak 0.5-4.5 s"}
                # Hash of the session without "commit": json.dumps(sort_keys=True, compact).
                body_sha = sha256_hex(json.dumps(session, sort_keys=True,
                                                 separators=(",", ":")).encode("utf-8"))
                session["commit"] = _commit_event("lotto_committed", {
                    "lotto": lotto_id, "draw_date": draw_date, "session_sha256": body_sha,
                    "protocol": lotto.LOTTO_PROTOCOL["id"],
                    "protocol_sha256": H(lotto.LOTTO_PROTOCOL),
                    "tickets": session["tickets"]})
                (folder / "session.json").write_text(json.dumps(session, indent=2),
                                                     encoding="utf-8")
                st.lotto = session
                st.phase, st.message = "finished", "Tickets committed — you may move now"
                await cue(CUE_END)
        except DeviceError as exc:
            st.phase, st.message = "error", f"device error ({exc.kind}): {exc.message}"
        except Exception as exc:  # report, never hide
            st.phase, st.message = "error", f"{type(exc).__name__}: {exc}"
        finally:
            keep_awake(False)
            st.running = False
            st.seconds_left = 0.0

    @app.post("/api/lotto")
    async def lotto_start(body: LottoIn) -> dict[str, Any]:
        lb = lab()
        if lb.series.running or lb.lock.locked():
            raise HTTPException(409, "the device is busy")
        lotto_id = f"L-{secrets.token_hex(6)}"
        base = lb.settings.data_dir / "lotto-test" if body.test else _lotto_dir()
        (base / lotto_id).mkdir(parents=True, exist_ok=True)
        lb.series = SeriesState(running=True, n=len(lotto.NUMBERS) + len(lotto.DIGITS),
                                phase="starting", stimulus_s=9.0)  # ball stays ~9 s
        lb.task = asyncio.create_task(_run_lotto(lotto_id, body.draw_date, body.stabilize_s,
                                                 body.test, body.irritants))
        return asdict(lb.series)

    @app.post("/api/lotto/protocol")
    async def lotto_protocol_commit() -> dict[str, Any]:
        """Pre-register the current ticket definitions (once per protocol hash)."""
        sha = H(lotto.LOTTO_PROTOCOL)
        row = lab().db.conn.execute(
            "SELECT seq, wall_utc, chain_hash FROM events WHERE type = 'lotto_protocol' "
            "AND payload LIKE ?", (f'%"{sha}"%',)).fetchone()
        if row:
            return {"seq": row["seq"], "utc": row["wall_utc"], "chain_hash": row["chain_hash"],
                    "protocol_sha256": sha, "new": False}
        commit = _commit_event("lotto_protocol", {"protocol": lotto.LOTTO_PROTOCOL,
                                                   "protocol_sha256": sha})
        return {**commit, "protocol_sha256": sha, "new": True}

    @app.get("/api/{game}/background", response_model=None)
    async def stage_background(game: str) -> FileResponse | JSONResponse:
        """Optional stage picture `data/<game>-background.(jpg|jpeg|png|webp)`; read on every
        request, so a replaced file is used from the next session on (kept out of git)."""
        if game not in ("lotto", "keno"):
            return JSONResponse({"detail": "unknown game"}, status_code=404)
        types = {".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".png": "image/png",
                 ".webp": "image/webp"}
        for ext, media in types.items():
            path = lab().settings.data_dir / f"{game}-background{ext}"
            if path.is_file():
                return FileResponse(path, media_type=media, headers={"Cache-Control": "no-store"})
        return JSONResponse({"detail": "no background"}, status_code=404)

    @app.get("/api/lotto")
    async def lotto_list() -> list[dict[str, Any]]:
        out = []
        for path in sorted(_lotto_dir().glob("L-*/session.json")):
            s = json.loads(path.read_text(encoding="utf-8"))
            res = path.with_name("result.json")
            s["result"] = json.loads(res.read_text(encoding="utf-8")) if res.is_file() else None
            out.append(s)
        return sorted(out, key=lambda s: s["commit"]["utc"], reverse=True)

    @app.post("/api/lotto/{lotto_id}/result")
    async def lotto_result(lotto_id: str, body: LottoResultIn) -> dict[str, Any]:
        session = _lotto_load(lotto_id)
        if len(set(body.numbers)) != 6 or not all(1 <= n <= 49 for n in body.numbers):
            raise HTTPException(422, "six different numbers 1-49")
        res_path = _lotto_dir() / lotto_id / "result.json"
        if res_path.is_file():
            raise HTTPException(409, "the result is already recorded")
        result = lotto.evaluate(session, body.numbers, body.superzahl)
        result["commit"] = _commit_event("lotto_result", {
            "lotto": lotto_id, "drawn": result["drawn"], "superzahl": body.superzahl})
        res_path.write_text(json.dumps(result, indent=2), encoding="utf-8")
        return result

    # ------------------------------------------------------------------ KENO
    def _keno_dir() -> Path:
        return lab().settings.data_dir / "keno"

    @app.post("/api/keno")
    async def keno_start(body: LottoIn) -> dict[str, Any]:
        lb = lab()
        if lb.series.running or lb.lock.locked():
            raise HTTPException(409, "the device is busy")
        keno_id = f"K-{secrets.token_hex(6)}"
        base = lb.settings.data_dir / "lotto-test" if body.test else _keno_dir()
        (base / keno_id).mkdir(parents=True, exist_ok=True)
        lb.series = SeriesState(running=True, n=len(keno.NUMBERS), phase="starting",
                                stimulus_s=9.0)
        lb.task = asyncio.create_task(_run_lotto(keno_id, body.draw_date, body.stabilize_s,
                                                 body.test, body.irritants, game="keno"))
        return asdict(lb.series)

    @app.post("/api/keno/protocol")
    async def keno_protocol_commit() -> dict[str, Any]:
        sha = H(keno.KENO_PROTOCOL)
        row = lab().db.conn.execute(
            "SELECT seq, wall_utc, chain_hash FROM events WHERE type = 'keno_protocol' "
            "AND payload LIKE ?", (f'%"{sha}"%',)).fetchone()
        if row:
            return {"seq": row["seq"], "utc": row["wall_utc"], "chain_hash": row["chain_hash"],
                    "protocol_sha256": sha, "new": False}
        commit = _commit_event("keno_protocol", {"protocol": keno.KENO_PROTOCOL,
                                                  "protocol_sha256": sha})
        return {**commit, "protocol_sha256": sha, "new": True}

    @app.post("/api/keno/hypotheses")
    async def keno_hypotheses_commit() -> dict[str, Any]:
        """Pre-register the primary KENO hypotheses (once per hash)."""
        sha = H(keno.HYPOTHESES)
        row = lab().db.conn.execute(
            "SELECT seq, wall_utc, chain_hash FROM events WHERE type = 'keno_hypotheses' "
            "AND payload LIKE ?", (f'%"{sha}"%',)).fetchone()
        if row:
            return {"seq": row["seq"], "utc": row["wall_utc"], "chain_hash": row["chain_hash"],
                    "sha256": sha, "new": False}
        commit = _commit_event("keno_hypotheses", {"hypotheses": keno.HYPOTHESES,
                                                    "sha256": sha})
        return {**commit, "sha256": sha, "new": True}

    def _keno_merged(path: Path) -> dict[str, Any]:
        """Session with rankings from a pre-draw addendum (if any) merged in."""
        s: dict[str, Any] = json.loads(path.read_text(encoding="utf-8"))
        add = path.with_name("addendum.json")
        if add.is_file():
            a = json.loads(add.read_text(encoding="utf-8"))
            s["rankings"] = {**s["rankings"], **a["rankings"]}
            s["addendum"] = {"commit": a["commit"], "rules": sorted(a["rankings"])}
        return s

    @app.post("/api/keno/{keno_id}/addendum")
    async def keno_addendum(keno_id: str) -> dict[str, Any]:
        """Compute rules added after the session (J) from its saved raw captures and commit
        them BEFORE the result is entered. Refused once a result exists."""
        if not re.fullmatch(r"K-[0-9a-f]{12}", keno_id):
            raise HTTPException(404, "unknown keno session")
        folder = _keno_dir() / keno_id
        if not (folder / "session.json").is_file():
            raise HTTPException(404, "unknown keno session")
        if (folder / "result.json").is_file():
            raise HTTPException(409, "the result is already recorded; an addendum is not allowed")
        if (folder / "addendum.json").is_file():
            raise HTTPException(409, "addendum already committed")
        s = json.loads((folder / "session.json").read_text(encoding="utf-8"))
        if "J_next" in s["rankings"]:
            raise HTTPException(409, "the session already contains J")
        caps = [_us(_samples(p.read_bytes())) for p in sorted(folder.glob("*.raw"))]
        if len(caps) != 2 * len(s["order"]) + 1:
            raise HTTPException(500, f"unexpected number of captures: {len(caps)}")
        step = lotto.recording_step(caps[:20])
        feats = [lotto.delayed_features(caps[2 * k + 1], s["onset_idx"][k], caps[2 * k + 2],
                                        step, caps[2 * k]) for k in range(len(s["order"]))]
        rk = {"J_next": keno.j_ranking(s["order"], feats)}
        payload = {"keno": keno_id, "draw_date": s["draw_date"],
                   "protocol": keno.KENO_PROTOCOL["id"],
                   "protocol_sha256": H(keno.KENO_PROTOCOL),
                   "raw_sha256": [sha256_hex(p.read_bytes())
                                  for p in sorted(folder.glob("*.raw"))],
                   "rankings": rk}
        commit = _commit_event("keno_addendum", payload)
        (folder / "addendum.json").write_text(json.dumps({**payload, "commit": commit},
                                                         indent=2), encoding="utf-8")
        return {"rankings": rk, "commit": commit}

    @app.get("/api/keno")
    async def keno_list() -> list[dict[str, Any]]:
        out = []
        for path in sorted(_keno_dir().glob("K-*/session.json")):
            s = _keno_merged(path)
            res = path.with_name("result.json")
            s["result"] = json.loads(res.read_text(encoding="utf-8")) if res.is_file() else None
            for k in ("scores", "rises", "changes", "onset_idx", "pre_trend", "delayed",
                      "raw_sha256"):
                s.pop(k, None)  # the tab needs rankings and results only
            out.append(s)
        return sorted(out, key=lambda s: s["commit"]["utc"], reverse=True)

    @app.post("/api/keno/{keno_id}/result")
    async def keno_result(keno_id: str, body: KenoResultIn) -> dict[str, Any]:
        if not re.fullmatch(r"K-[0-9a-f]{12}", keno_id):
            raise HTTPException(404, "unknown keno session")
        path = _keno_dir() / keno_id / "session.json"
        if not path.is_file():
            raise HTTPException(404, "unknown keno session")
        if len(set(body.numbers)) != 20 or not all(1 <= n <= 70 for n in body.numbers):
            raise HTTPException(422, "twenty different numbers 1-70")
        res_path = path.with_name("result.json")
        if res_path.is_file():
            raise HTTPException(409, "the result is already recorded")
        result = keno.evaluate(_keno_merged(path), body.numbers)
        result["commit"] = _commit_event("keno_result", {"keno": keno_id,
                                                         "drawn": result["drawn"]})
        res_path.write_text(json.dumps(result, indent=2), encoding="utf-8")
        return result

    @app.post("/api/lab/stimulus-test")
    async def stimulus_test() -> dict[str, Any]:
        lb = lab()
        if lb.series.running or lb.lock.locked():
            raise HTTPException(409, "the device is busy")
        lb.series = SeriesState(running=True, n=10, phase="starting", stimulus_s=2.0)
        lb.task = asyncio.create_task(_run_stimulus_test(60.0))
        return asdict(lb.series)

    @app.post("/api/series/stop")
    async def stop_series() -> dict[str, Any]:
        """Stops at the next wait; a trial in progress is always completed."""
        lab().series.stop_requested = True
        return asdict(lab().series)

    async def _reveal(trial_id: str) -> dict[str, Any]:
        lb = lab()
        try:
            r = lb.store.reveal(lb.sample(), trial_id)
        except StoreError as exc:
            raise HTTPException(409, str(exc)) from exc
        lb.last_reveal_mono = lb.clock.mono_ns()
        sess = lb.db.conn.execute("SELECT session_id FROM trials WHERE id = ?",
                                  (trial_id,)).fetchone()[0]
        row = lb.store.session_row(sess)
        if row["target_revealed"]:
            revealed = lb.db.conn.execute(
                "SELECT COUNT(*) FROM trials WHERE session_id = ? AND state = 'REVEALED'",
                (sess,)).fetchone()[0]
            if revealed >= row["target_revealed"]:
                lb.store.close_session(lb.sample(), sess, "target reached")
        return {"trial_id": trial_id, "prediction": r.label, "outcome": r.outcome,
                "hit": r.hit, "recovered_reveal": r.recovered_reveal}

    @app.post("/api/trials/{trial_id}/reveal")
    async def reveal(trial_id: str) -> dict[str, Any]:
        return await _reveal(trial_id)

    @app.get("/api/trials/{trial_id}")
    async def trial(trial_id: str) -> dict[str, Any]:
        """Public view: never contains prediction or outcome before REVEALED."""
        lb = lab()
        row = lb.db.conn.execute("SELECT * FROM v_trial_public WHERE id = ?",
                                 (trial_id,)).fetchone()
        if row is None:
            raise HTTPException(404, "unknown trial")
        data = dict(row)
        if data["state"] == TrialState.REVEALED.value:
            rev = lb.db.conn.execute("SELECT label, outcome, hit FROM v_revealed_trials "
                                     "WHERE id = ?", (trial_id,)).fetchone()
            data.update(prediction=rev["label"], outcome=rev["outcome"], hit=bool(rev["hit"]))
        return data

    @app.get("/api/trials/{trial_id}/signal")
    async def trial_signal(trial_id: str) -> dict[str, Any]:
        lb = lab()
        row = lb.db.conn.execute(
            "SELECT c.payload, q.qc_json FROM captures c LEFT JOIN capture_qc q USING (trial_id) "
            "WHERE c.trial_id = ?", (trial_id,)).fetchone()
        if row is None:
            raise HTTPException(404, "no capture")
        samples = _samples(row[0])
        return {"rate_hz": RATE_HZ, "unit": "uS (approx.)", "baseline_n": BASELINE_N,
                "window_n": WINDOW_N if len(samples) >= WINDOW_N else 0,
                "samples": _us(samples), "qc": json.loads(row[1]) if row[1] else None}

    @app.post("/api/sessions/{session_id}/close")
    async def close_session(session_id: str) -> dict[str, Any]:
        lb = lab()
        lb.store.close_session(lb.sample(), session_id, "closed by operator")
        return lb.store.session_row(session_id)

    # ------------------------------------------------------------------ Research

    @app.get("/api/research")
    async def research() -> dict[str, Any]:
        lb = lab()
        conn = lb.db.conn
        trials = [dict(r) for r in conn.execute(
            "SELECT t.id, t.session_id, t.idx, t.state, t.void_reason, t.interruption_reason, "
            "t.recovered_reveal, t.provenance, s.phase, s.protocol_id, e.wall_utc AS created_utc, "
            "v.label AS prediction, v.outcome, v.hit FROM trials t "
            "JOIN sessions s ON s.id = t.session_id "
            "JOIN events e ON e.seq = t.created_seq "
            "LEFT JOIN v_revealed_trials v ON v.id = t.id ORDER BY t.created_seq DESC")]
        groups: dict[str, Any] = {}
        for prov in ("esp32", "simulated"):
            for phase in ("training", "confirmatory", "validation"):
                rows = [t for t in trials if t["provenance"] == prov and t["phase"] == phase
                        and t["protocol_id"] == PROTOCOL_ID]
                revealed = [t for t in rows if t["state"] == "REVEALED"]
                hits = sum(1 for t in revealed if t["hit"])
                summary = summarize(hits, len(revealed))
                summary["attempts"] = len(rows)
                summary["void"] = sum(1 for t in rows if t["state"] == "VOID_PRE_COMMIT")
                summary["void_motion"] = sum(
                    1 for t in rows if t["state"] == "VOID_PRE_COMMIT" and t["void_reason"]
                    == "qc_failed")
                summary["interrupted"] = sum(
                    1 for t in rows if t["state"] == "INTERRUPTED_POST_COMMIT")
                if phase == "confirmatory" and prov == "esp32":
                    complete = len(revealed) >= CONFIRMATORY_TARGET
                    summary["status"] = "complete" if complete else "INCOMPLETE"
                    summary["p_value"] = binom_two_sided_p(hits, len(revealed)) if complete \
                        else None
                else:
                    summary["status"] = "debug (not analysed)" if phase == "validation" \
                        else "exploratory"
                    summary["p_value"] = None
                groups[f"{prov}/{phase}"] = summary
        return {"protocol": PROTOCOL_ID, "groups": groups, "trials": trials[:500]}

    def _revealed(phase: str | None = None) -> list[dict[str, Any]]:
        lb = lab()
        sql = ("SELECT v.id, v.label, v.outcome, v.hit, v.phase, t.model_id, s.closed_seq "
               "FROM v_revealed_trials v JOIN trials t ON t.id = v.id "
               "JOIN sessions s ON s.id = t.session_id "
               "WHERE v.provenance = ? AND s.protocol_id = ?")
        args: list[Any] = [lb.provenance, PROTOCOL_ID]
        if phase:
            sql += " AND v.phase = ?"
            args.append(phase)
        return [dict(r) for r in lb.db.conn.execute(sql + " ORDER BY t.created_seq", args)]

    @app.get("/api/research/models")
    async def compare_models() -> dict[str, Any]:
        """Each model on the trials it predicted, next to simple baselines on the same trials."""
        lb = lab()
        trials = _revealed()
        outcomes = [t["outcome"] for t in trials]
        baselines: dict[str, list[bool]] = {"always RED": [], "always BLACK": [],
                                            "alternating": [], "previous outcome": []}
        for i, out in enumerate(outcomes):
            baselines["always RED"].append(out == "RED")
            baselines["always BLACK"].append(out == "BLACK")
            baselines["alternating"].append(out == ("RED" if i % 2 == 0 else "BLACK"))
            if i > 0:
                baselines["previous outcome"].append(out == outcomes[i - 1])
        rows = []
        for model_id in dict.fromkeys(t["model_id"] for t in trials):
            mine = [t for t in trials if t["model_id"] == model_id]
            model = registry.get_model(lb.db, model_id)
            hits = sum(1 for t in mine if t["hit"])
            rows.append({"model": model_id, "family": model["family"], "status": model["status"],
                         **summarize(hits, len(mine)),
                         "cumulative": _cumulative([bool(t["hit"]) for t in mine])})
        base_rows = [{"model": name, "family": "baseline", "status": "",
                      **summarize(sum(v), len(v)), "cumulative": _cumulative(v)}
                     for name, v in baselines.items()]
        return {"provenance": lb.provenance, "protocol": PROTOCOL_ID, "n_trials": len(trials),
                "models": rows, "baselines": base_rows}

    @app.get("/api/research/response")
    async def stimulus_response() -> dict[str, Any]:
        """Mean GSR change before (prediction window) and after the stimulus, per outcome.

        Post-stimulus = manipulation check (does the emotional stimulus evoke a response?).
        Pre-stimulus = what the hypothesis is about. Descriptive only.
        """
        lb = lab()
        rows = lb.db.conn.execute(
            "SELECT v.id, v.outcome, v.phase, t.session_id, c.payload, f.vector_json "
            "FROM v_revealed_trials v JOIN trials t ON t.id = v.id "
            "JOIN sessions s ON s.id = t.session_id JOIN captures c ON c.trial_id = t.id "
            "JOIN features f ON f.trial_id = t.id "
            "WHERE v.provenance = ? AND s.protocol_id = ? ORDER BY t.created_seq",
            (lb.provenance, PROTOCOL_ID)).fetchall()
        step = RATE_HZ // 5  # 0.2 s points

        def curve(values: list[float], base_n: int, n: int) -> list[float]:
            if len(values) < n:
                return []
            base = sum(values[:base_n]) / base_n
            return [sum(values[i:i + step]) / step - base for i in range(0, n - step + 1, step)]

        def mean_curve(curves: list[list[float]]) -> list[float]:
            curves = [c for c in curves if c]
            if not curves:
                return []
            width = min(len(c) for c in curves)
            return [round(sum(c[i] for c in curves) / len(curves), 4) for i in range(width)]

        pre: dict[str, list[list[float]]] = {"RED": [], "BLACK": []}
        post: dict[str, list[list[float]]] = {"RED": [], "BLACK": []}
        peaks: dict[str, list[float]] = {"RED": [], "BLACK": []}
        calm: dict[str, list[float]] = {}
        runs: dict[str, int] = {}
        post_n = int(POST_CAPTURE_S * RATE_HZ) - step
        for r in rows:
            out = r["outcome"]
            pre[out].append(curve(_us(_samples(r["payload"]))[:WINDOW_N], BASELINE_N, WINDOW_N))
            path = lb.settings.data_dir / "post-stimulus" / r["session_id"] / f"{r['id']}.raw"
            if path.is_file():
                c = curve(_us(_samples(path.read_bytes())), RATE_HZ // 2, post_n)
                post[out].append(c)
                if c:
                    window = c[5:30]  # 1-6 s after the stimulus
                    peaks[out].append(max(window) if window else 0.0)
            run = runs.get(r["session_id"], 0)
            bucket = str(min(run, 3)) + ("+" if run >= 3 else "")
            features = json.loads(r["vector_json"])
            if len(features) == 5:
                calm.setdefault(bucket, []).append(features[1] / 1000)  # delta_scl in uS
            runs[r["session_id"]] = run + 1 if out == "BLACK" else 0

        def avg(xs: list[float]) -> float | None:
            return round(sum(xs) / len(xs), 4) if xs else None

        return {
            "provenance": lb.provenance, "protocol": PROTOCOL_ID, "unit": "uS change",
            "step_s": step / RATE_HZ,
            "pre": {k: mean_curve(v) for k, v in pre.items()},
            "post": {k: mean_curve(v) for k, v in post.items()},
            "n_pre": {k: len(v) for k, v in pre.items()},
            "n_post": {k: len(v) for k, v in post.items()},
            "post_peak_mean": {k: avg(v) for k, v in peaks.items()},
            "expectation": {k: {"n": len(v), "mean_delta_scl_us": avg(v)}
                            for k, v in sorted(calm.items())},
        }

    @app.get("/api/ai/data")
    async def training_data() -> dict[str, Any]:
        rows = _revealed("training")
        usable = [r for r in rows if r["closed_seq"] is not None]
        return {"usable": len(usable), "usable_red": sum(r["outcome"] == "RED" for r in usable),
                "open_sessions": len(rows) - len(usable), "minimum": 10,
                "features": FEATURES_VERSION}

    # ------------------------------------------------------------------ AI Studio

    @app.get("/api/ai/models")
    async def models() -> dict[str, Any]:
        lb = lab()
        return {"active": registry.active_model_id(lb.db), "models": registry.list_models(lb.db)}

    @app.post("/api/ai/train")
    async def train_model() -> dict[str, Any]:
        lb = lab()
        rows = lb.db.conn.execute(
            "SELECT t.id, f.vector_json, v.outcome FROM v_revealed_trials v "
            "JOIN trials t ON t.id = v.id JOIN features f ON f.trial_id = t.id "
            "JOIN sessions s ON s.id = t.session_id "
            "WHERE v.phase = 'training' AND v.provenance = ? AND s.protocol_id = ? "
            "AND s.closed_seq IS NOT NULL ORDER BY t.created_seq",
            (lb.provenance, PROTOCOL_ID)).fetchall()
        data = [TrainingRow(r[0], json.loads(r[1]), r[2] == "RED") for r in rows]
        try:
            artifact = train(data, version=FEATURES_VERSION, created_utc=lb.clock.utc_iso())
        except ValueError as exc:
            raise HTTPException(409, f"{exc} (only closed training sessions are used)") from exc
        artifact["training"]["provenance"] = lb.provenance
        artifact["training"]["protocol"] = PROTOCOL_ID
        model_id = registry.add_model(lb.db, lb.sample(), artifact)
        return registry.get_model(lb.db, model_id)

    @app.post("/api/ai/models/{model_id}/activate")
    async def activate(model_id: str) -> dict[str, Any]:
        lb = lab()
        try:
            registry.set_active(lb.db, model_id)
        except LookupError as exc:
            raise HTTPException(404, str(exc)) from exc
        return {"active": model_id}

    @app.post("/api/ai/models/{model_id}/freeze")
    async def freeze(model_id: str) -> dict[str, Any]:
        lb = lab()
        try:
            registry.freeze_model(lb.db, lb.sample(), model_id)
        except LookupError as exc:
            raise HTTPException(404, str(exc)) from exc
        return registry.get_model(lb.db, model_id)

    @app.get("/api/ai/explain/{trial_id}")
    async def explain(trial_id: str) -> dict[str, Any]:
        lb = lab()
        row = lb.db.conn.execute(
            "SELECT f.vector_json, t.model_id, t.state FROM trials t "
            "JOIN features f ON f.trial_id = t.id WHERE t.id = ?", (trial_id,)).fetchone()
        if row is None or row["state"] != "REVEALED":
            raise HTTPException(404, "explanations are shown for revealed trials only")
        model = registry.get_model(lb.db, row["model_id"])
        return {"model": model["id"], "family": model["family"],
                "contributions": contributions(model["artifact"], json.loads(row[0]))}

    # ------------------------------------------------------------------ static UI

    if static_dir is not None and static_dir.is_dir():
        app.mount("/assets", StaticFiles(directory=static_dir / "assets"), name="assets")

        @app.get("/")
        async def index() -> FileResponse:
            return FileResponse(static_dir / "lab.html")

    return app
