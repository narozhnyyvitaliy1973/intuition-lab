"""Engine + storage integration: ordering, atomicity, recovery and confidentiality."""

from __future__ import annotations

import asyncio
import sqlite3
from dataclasses import dataclass, field
from pathlib import Path

import pytest
from hypothesis import HealthCheck, given, settings
from hypothesis import strategies as st

from intuition_lab.bootstrap import ConstantPredictor, SignalEvaluator
from intuition_lab.core.clock import VirtualClock
from intuition_lab.core.errors import DeviceError
from intuition_lab.core.sealed import SealedOutcome
from intuition_lab.core.types import CaptureSpec, ClockSample, RawCapture, TrialState
from intuition_lab.devices.esp32.adapter import Esp32Source
from intuition_lab.devices.esp32.config import Esp32Config
from intuition_lab.devices.esp32.fake import FakeEsp32Transport, FakeFaults
from intuition_lab.engine.recovery import recover
from intuition_lab.engine.runner import TrialRunner
from intuition_lab.rng.generator import CsprngGenerator
from intuition_lab.signal.quality import QcParams
from intuition_lab.storage.chain import verify_chain
from intuition_lab.storage.db import Database
from intuition_lab.storage.trials import TrialStore

SPEC = CaptureSpec.from_seconds(6.0)


class SimulatedCrash(BaseException):
    """Stands in for a process crash: not caught by `except Exception`."""


@dataclass
class CrashAt:
    name: str | None = None
    seen: list[str] = field(default_factory=list)

    def point(self, name: str) -> None:
        self.seen.append(name)
        if name == self.name:
            raise SimulatedCrash(name)


class PoisonedGenerator:
    def draw(self) -> SealedOutcome:
        raise AssertionError("the generator must not be called")


class FailingGenerator:
    calls = 0

    def draw(self) -> SealedOutcome:
        self.calls += 1
        raise RuntimeError("entropy source failure")


@dataclass
class Lab:
    db_path: Path
    clock: VirtualClock
    db: Database
    store: TrialStore
    transport: FakeEsp32Transport
    runner: TrialRunner
    session_id: str

    def sample(self) -> ClockSample:
        return ClockSample(self.clock.utc_iso(), self.clock.mono_ns(), self.clock.run_id)

    def reopen(self) -> TrialStore:
        """Simulate a process restart: new run id, new connection, recovery."""
        self.db.close()
        self.clock.new_run(downtime_s=5)
        self.db = Database.open(self.db_path)
        self.store = TrialStore(self.db)
        self.store.register_run(self.sample(), "test", "virtual")
        return self.store


def make_lab(tmp_path: Path, *, faults: CrashAt | None = None, generator: object = None,
             fake_faults: FakeFaults | None = None) -> Lab:
    clock = VirtualClock()
    db_path = tmp_path / "research.db"
    db = Database.open(db_path)
    store = TrialStore(db, faults=faults)
    sample = ClockSample(clock.utc_iso(), clock.mono_ns(), clock.run_id)
    store.register_run(sample, "test", "virtual")
    session_id = store.create_session(
        ClockSample(clock.utc_iso(), clock.mono_ns(), clock.run_id),
        phase="demo", provenance="simulated", participant=None,
    )
    transport = FakeEsp32Transport(clock=clock, faults=fake_faults or FakeFaults())
    source = Esp32Source(Esp32Config(host="fake"), transport, clock)
    runner = TrialRunner(
        store=store, source=source,
        evaluator=SignalEvaluator(QcParams(n_samples=300), baseline_n=100),
        predictor=ConstantPredictor(), generator=generator or CsprngGenerator(), clock=clock,
        faults=faults,
    )
    return Lab(db_path, clock, db, store, transport, runner, session_id)


def run(lab: Lab) -> object:
    return asyncio.run(lab.runner.run_trial(lab.session_id, None, SPEC))


def events_of(db: Database, trial_id: str) -> list[tuple[int, str]]:
    rows = db.conn.execute("SELECT seq, type FROM events WHERE trial_id = ? ORDER BY seq",
                           (trial_id,)).fetchall()
    return [(r[0], r[1]) for r in rows]


# ---------------------------------------------------------------------------------------------


def test_nominal_trial_ordering_and_chain(tmp_path: Path) -> None:
    lab = make_lab(tmp_path)
    result = run(lab)
    assert result.state is TrialState.OUTCOME_GENERATED  # type: ignore[attr-defined]
    revealed = lab.runner.reveal(result.trial_id)  # type: ignore[attr-defined]
    assert revealed.hit == (revealed.label == revealed.outcome)
    types = [t for _, t in events_of(lab.db, revealed.trial_id)]
    assert types == ["TRIAL_CREATED", "CAPTURE_STARTED", "CAPTURE_COMPLETED", "QC_EVALUATED",
                     "PREDICTION_MADE", "COMMITTED", "OUTCOME_GENERATED", "TRIAL_REVEALED"]
    assert verify_chain(lab.db.conn) == []
    # reveal is idempotent
    assert lab.runner.reveal(revealed.trial_id) == revealed


def test_raw_payload_stored_verbatim_before_qc(tmp_path: Path) -> None:
    lab = make_lab(tmp_path)
    result = run(lab)
    row = lab.db.conn.execute(
        "SELECT c.payload, c.payload_sha256, c.event_seq AS cseq, q.event_seq AS qseq "
        "FROM captures c JOIN capture_qc q USING (trial_id) WHERE trial_id = ?",
        (result.trial_id,),  # type: ignore[attr-defined]
    ).fetchone()
    import hashlib

    assert hashlib.sha256(row["payload"]).hexdigest() == row["payload_sha256"]
    assert row["cseq"] < row["qseq"]


def test_capturing_is_durable_before_device_call(tmp_path: Path) -> None:
    lab = make_lab(tmp_path)
    seen: list[str] = []
    original = lab.runner.source.acquire

    async def spy(spec: CaptureSpec) -> RawCapture:
        reader = sqlite3.connect(str(lab.db_path))
        seen.append(reader.execute("SELECT state FROM trials ORDER BY created_seq DESC LIMIT 1")
                    .fetchone()[0])
        reader.close()
        return await original(spec)

    lab.runner.source.acquire = spy  # type: ignore[method-assign]
    run(lab)
    assert seen == ["CAPTURING"]


def test_qc_failure_voids_without_prediction(tmp_path: Path) -> None:
    lab = make_lab(tmp_path, fake_faults=FakeFaults(truncate_rows=50))
    result = run(lab)
    assert result.state is TrialState.VOID_PRE_COMMIT  # type: ignore[attr-defined]
    assert lab.store.trial(result.trial_id).void_reason == "qc_failed"  # type: ignore[attr-defined]
    assert lab.db.conn.execute("SELECT COUNT(*) FROM predictions").fetchone()[0] == 0
    assert lab.db.conn.execute("SELECT COUNT(*) FROM outcomes").fetchone()[0] == 0


def test_device_error_voids(tmp_path: Path) -> None:
    lab = make_lab(tmp_path, fake_faults=FakeFaults(fail_tcp="unreachable"))
    result = run(lab)
    assert result.state is TrialState.VOID_PRE_COMMIT  # type: ignore[attr-defined]
    assert result.reason == "device_error"  # type: ignore[attr-defined]


def test_generator_failure_interrupts_without_retry(tmp_path: Path) -> None:
    generator = FailingGenerator()
    lab = make_lab(tmp_path, generator=generator)
    result = run(lab)
    assert result.state is TrialState.INTERRUPTED_POST_COMMIT  # type: ignore[attr-defined]
    assert result.reason == "rng_failure" and generator.calls == 1  # type: ignore[attr-defined]
    assert lab.db.conn.execute("SELECT COUNT(*) FROM outcomes").fetchone()[0] == 0


EXPECTED_AFTER_CRASH = {
    "after_trial_created": (TrialState.VOID_PRE_COMMIT, "crash"),
    "after_capture_started": (TrialState.VOID_PRE_COMMIT, "crash"),
    "after_capture_stored": (TrialState.VOID_PRE_COMMIT, "crash"),
    "after_qc": (TrialState.VOID_PRE_COMMIT, "crash"),
    "after_prediction": (TrialState.VOID_PRE_COMMIT, "crash"),
    "before_commit": (TrialState.VOID_PRE_COMMIT, "crash"),
    "mid_commit_tx": (TrialState.VOID_PRE_COMMIT, "crash"),  # rolled back to PREDICTED
    "after_commit": (TrialState.INTERRUPTED_POST_COMMIT, "crash"),
    "after_draw": (TrialState.INTERRUPTED_POST_COMMIT, "crash"),
    "mid_outcome_tx": (TrialState.INTERRUPTED_POST_COMMIT, "crash"),  # rolled back
    "after_outcome_persisted": (TrialState.OUTCOME_GENERATED, None),
}


@pytest.mark.parametrize("point", sorted(EXPECTED_AFTER_CRASH))
def test_crash_recovery_never_draws(tmp_path: Path, point: str) -> None:
    lab = make_lab(tmp_path, faults=CrashAt(point))
    with pytest.raises(SimulatedCrash):
        run(lab)
    store = lab.reopen()
    report = recover(store, lab.sample())  # recovery has no generator at all
    trial = store.non_terminal_trials() or [
        store.trial(r[0]) for r in lab.db.conn.execute("SELECT id FROM trials")
    ]
    row = store.trial(trial[0].id)
    expected_state, expected_reason = EXPECTED_AFTER_CRASH[point]
    assert row.state is expected_state
    assert (row.void_reason or row.interruption_reason) == expected_reason
    assert verify_chain(lab.db.conn) == []
    if expected_state is TrialState.OUTCOME_GENERATED:
        assert report.pending_reveal == [row.id]
        revealed = store.reveal(lab.sample(), row.id)
        assert revealed.recovered_reveal is True
    else:
        assert lab.db.conn.execute("SELECT COUNT(*) FROM outcomes").fetchone()[0] == 0


def test_mid_transaction_crash_rolls_back_completely(tmp_path: Path) -> None:
    lab = make_lab(tmp_path, faults=CrashAt("mid_commit_tx"))
    before = lab.db.conn.execute("SELECT MAX(seq) FROM events").fetchone()[0]
    with pytest.raises(SimulatedCrash):
        run(lab)
    trial_id = lab.db.conn.execute("SELECT id FROM trials").fetchone()[0]
    assert lab.store.trial(trial_id).state is TrialState.PREDICTED
    assert lab.db.conn.execute("SELECT COUNT(*) FROM commitments").fetchone()[0] == 0
    types = [t for _, t in events_of(lab.db, trial_id)]
    assert "COMMITTED" not in types
    seqs = [r[0] for r in lab.db.conn.execute("SELECT seq FROM events ORDER BY seq")]
    assert seqs == list(range(1, len(seqs) + 1)) and seqs[-1] > before


def test_recovery_with_poisoned_generator_in_scope(tmp_path: Path) -> None:
    lab = make_lab(tmp_path, faults=CrashAt("after_commit"))
    with pytest.raises(SimulatedCrash):
        run(lab)
    lab.runner.generator = PoisonedGenerator()
    store = lab.reopen()
    report = recover(store, lab.sample())
    assert len(report.interrupted) == 1


# --- database-level enforcement -----------------------------------------------------------


def test_triggers_reject_out_of_order_and_mutation(tmp_path: Path) -> None:
    lab = make_lab(tmp_path)
    result = run(lab)
    trial_id = result.trial_id  # type: ignore[attr-defined]
    conn = lab.db.conn
    with pytest.raises(sqlite3.DatabaseError):
        conn.execute("UPDATE events SET type = 'X' WHERE seq = 1")
    with pytest.raises(sqlite3.DatabaseError):
        conn.execute("DELETE FROM events WHERE seq = 1")
    with pytest.raises(sqlite3.DatabaseError):
        conn.execute("UPDATE commitments SET commit_hash = 'x'")
    with pytest.raises(sqlite3.DatabaseError):
        conn.execute("UPDATE trials SET state = 'CREATED' WHERE id = ?", (trial_id,))
    with pytest.raises(sqlite3.DatabaseError):  # non-gapless event
        conn.execute(
            "INSERT INTO events (seq, scope, type, wall_utc, mono_ns, run_id, payload, "
            "event_hash, chain_hash) VALUES (999, 'g', 'X', 'w', '0', 'r', '{}', 'h', 'c')"
        )


def test_outcome_without_commitment_is_rejected(tmp_path: Path) -> None:
    lab = make_lab(tmp_path, faults=CrashAt("after_prediction"))
    with pytest.raises(SimulatedCrash):
        run(lab)
    trial_id = lab.db.conn.execute("SELECT id FROM trials").fetchone()[0]
    sealed = SealedOutcome("RED")
    with pytest.raises(sqlite3.DatabaseError):
        lab.store.store_outcome(lab.sample(), trial_id, sealed, t_commit_returned_ns=0,
                                t_draw_ns=1)
    assert lab.db.conn.execute("SELECT COUNT(*) FROM outcomes").fetchone()[0] == 0


def test_confirmatory_requires_esp32_and_frozen_model(tmp_path: Path) -> None:
    lab = make_lab(tmp_path)
    with pytest.raises(sqlite3.DatabaseError):
        lab.store.create_session(lab.sample(), phase="confirmatory", provenance="simulated",
                                 participant=None)


def test_public_view_has_no_label_or_outcome(tmp_path: Path) -> None:
    lab = make_lab(tmp_path)
    run(lab)
    columns = [d[0] for d in lab.db.conn.execute("SELECT * FROM v_trial_public").description]
    assert not {"label", "outcome", "value", "hit"} & set(columns)


def test_commit_hash_does_not_reveal_label(tmp_path: Path) -> None:
    lab = make_lab(tmp_path)
    result = run(lab)
    trial_id = result.trial_id  # type: ignore[attr-defined]
    from intuition_lab.core.canonical import H, parse

    record = parse(lab.db.conn.execute("SELECT record_json FROM commitments WHERE trial_id = ?",
                                       (trial_id,)).fetchone()[0])
    public = lab.store.commit_hash(trial_id)
    for label in ("RED", "BLACK"):  # without the secret salt, guessing the label fails
        guess = {**record, "label": label, "salt": "0" * 32}
        assert H(guess) != public


def test_device_error_class_mapping() -> None:
    assert DeviceError("timeout", "x").kind == "timeout"


# --- property: any crash point leaves a consistent, verifiable database -----------------

POINTS = sorted(EXPECTED_AFTER_CRASH)


@settings(
    max_examples=25, deadline=None, suppress_health_check=[HealthCheck.function_scoped_fixture]
)
@given(st.lists(st.sampled_from([*POINTS, None]), min_size=1, max_size=4))
def test_property_crash_sequences(tmp_path_factory: pytest.TempPathFactory,
                                  plan: list[str | None]) -> None:
    tmp = tmp_path_factory.mktemp("prop")
    lab = make_lab(tmp)
    faults = CrashAt()
    lab.store.faults = faults
    lab.runner.faults = faults
    for point in plan:
        faults.name = point
        try:
            result = run(lab)
            if result.state is TrialState.OUTCOME_GENERATED:  # type: ignore[attr-defined]
                lab.runner.reveal(result.trial_id)  # type: ignore[attr-defined]
        except SimulatedCrash:
            store = lab.reopen()
            store.faults = faults
            faults.name = None
            recover(store, lab.sample())
            lab.runner.store = store
    conn = lab.db.conn
    assert verify_chain(conn) == []
    states = [r[0] for r in conn.execute("SELECT state FROM trials")]
    assert all(s in {"REVEALED", "VOID_PRE_COMMIT", "INTERRUPTED_POST_COMMIT",
                     "OUTCOME_GENERATED"} for s in states)
    # every outcome has an earlier commitment; every trial state matches its newest event
    bad = conn.execute(
        "SELECT COUNT(*) FROM outcomes o JOIN commitments c USING (trial_id) "
        "WHERE o.event_seq <= c.event_seq").fetchone()[0]
    assert bad == 0
    mismatch = conn.execute(
        "SELECT COUNT(*) FROM trials t JOIN state_event_map m ON m.state = t.state "
        "WHERE m.event_type IS NOT (SELECT type FROM events e WHERE e.trial_id = t.id "
        "ORDER BY seq DESC LIMIT 1)").fetchone()[0]
    assert mismatch == 0
