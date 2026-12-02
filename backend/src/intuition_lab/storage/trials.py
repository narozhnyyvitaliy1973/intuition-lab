"""Trial store: one SQLite write transaction per state change (design section 4.2).

Statement order inside every transaction: event -> records (with event_seq) -> state UPDATE.
The database triggers enforce ordering; this module never updates or deletes records.
"""

from __future__ import annotations

import json
import secrets
import uuid
from typing import Any

from ..core.canonical import H, canonical
from ..core.hashing import sha256_hex
from ..core.ports import FaultInjector, NoFaults
from ..core.sealed import SealedOutcome
from ..core.types import (
    PRE_COMMIT_STATES,
    ClockSample,
    Label,
    Phase,
    Provenance,
    RawCapture,
    RevealResult,
    TrialRow,
    TrialState,
)
from . import vault
from .chain import GLOBAL_SCOPE, append_event
from .db import Database


class StoreError(Exception):
    pass


def _new_id(prefix: str) -> str:
    return f"{prefix}-{uuid.uuid4().hex[:16]}"


class TrialStore:
    def __init__(self, db: Database, faults: FaultInjector | None = None) -> None:
        self.db = db
        self.faults = faults or NoFaults()

    # -- runs, participants, sessions ----------------------------------------------------------

    def register_run(self, sample: ClockSample, software: str, clock_kind: str) -> None:
        with self.db.transaction() as tx:
            append_event(tx, scope=GLOBAL_SCOPE, session_id=None, trial_id=None,
                         type_="RUN_STARTED", payload={"software": software,
                                                       "clock": clock_kind}, sample=sample)
            tx.execute("INSERT INTO runs VALUES (?,?,?,?)",
                       (sample.run_id, sample.utc, software, clock_kind))

    def ensure_participant(self, sample: ClockSample, pseudonym: str) -> None:
        with self.db.transaction() as tx:
            if tx.execute("SELECT 1 FROM participants WHERE pseudonym = ?",
                          (pseudonym,)).fetchone():
                return
            append_event(tx, scope=GLOBAL_SCOPE, session_id=None, trial_id=None,
                         type_="PARTICIPANT_ADDED", payload={"pseudonym": pseudonym},
                         sample=sample)
            tx.execute("INSERT INTO participants (pseudonym, created_utc) VALUES (?, ?)",
                       (pseudonym, sample.utc))

    def create_session(
        self,
        sample: ClockSample,
        *,
        phase: Phase,
        provenance: Provenance,
        participant: str | None,
        protocol_id: str | None = None,
        model_id: str | None = None,
        target_revealed: int | None = None,
        max_attempts: int | None = None,
    ) -> str:
        session_id = _new_id("s")
        with self.db.transaction() as tx:
            seq = append_event(
                tx, scope=session_id, session_id=session_id, trial_id=None,
                type_="SESSION_CREATED",
                payload={"phase": phase, "provenance": provenance, "participant": participant,
                         "protocol": protocol_id, "model": model_id,
                         "target_revealed": target_revealed, "max_attempts": max_attempts},
                sample=sample,
            )
            tx.execute(
                "INSERT INTO sessions (id, kind, phase, provenance, protocol_id, model_id, "
                "participant, run_id, started_seq, target_revealed, max_attempts) "
                "VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                (session_id, "experiment", phase, provenance, protocol_id, model_id, participant,
                 sample.run_id, seq, target_revealed, max_attempts),
            )
        return session_id

    def close_session(self, sample: ClockSample, session_id: str, reason: str) -> None:
        with self.db.transaction() as tx:
            seq = append_event(tx, scope=session_id, session_id=session_id, trial_id=None,
                               type_="SESSION_CLOSED", payload={"reason": reason}, sample=sample)
            tx.execute("UPDATE sessions SET closed_seq = ? WHERE id = ? AND closed_seq IS NULL",
                       (seq, session_id))

    def session_row(self, session_id: str) -> dict[str, Any]:
        row = self.db.conn.execute("SELECT * FROM sessions WHERE id = ?", (session_id,)).fetchone()
        if row is None:
            raise StoreError("unknown session")
        return dict(row)

    # -- T1 create --------------------------------------------------------------------------

    def create_trial(self, sample: ClockSample, session_id: str, model_id: str | None) -> str:
        trial_id = _new_id("t")
        with self.db.transaction() as tx:
            session = tx.execute("SELECT provenance FROM sessions WHERE id = ?",
                                 (session_id,)).fetchone()
            if session is None:
                raise StoreError("unknown session")
            idx = int(tx.execute("SELECT COUNT(*) FROM trials WHERE session_id = ?",
                                 (session_id,)).fetchone()[0]) + 1
            seq = append_event(tx, scope=session_id, session_id=session_id, trial_id=trial_id,
                               type_="TRIAL_CREATED", payload={"idx": idx, "model": model_id},
                               sample=sample)
            tx.execute(
                "INSERT INTO trials (id, session_id, idx, provenance, model_id, state, "
                "created_seq) VALUES (?,?,?,?,?,?,?)",
                (trial_id, session_id, idx, session["provenance"], model_id,
                 TrialState.CREATED.value, seq),
            )
        self.faults.point("after_trial_created")
        return trial_id

    # -- T2 capture started (durable before the device is contacted) -----------------------

    def start_capture(self, sample: ClockSample, trial_id: str, nonce: int | None) -> None:
        with self.db.transaction() as tx:
            session_id = self._session_of(tx, trial_id)
            append_event(tx, scope=session_id, session_id=session_id, trial_id=trial_id,
                         type_="CAPTURE_STARTED", payload={"nonce": nonce}, sample=sample)
            self._set_state(tx, trial_id, TrialState.CAPTURING)
        self.faults.point("after_capture_started")

    # -- T3 raw payload, verbatim, before any parsing ---------------------------------------

    def store_capture(
        self, sample: ClockSample, trial_id: str, raw: RawCapture, prev_payload_sha256: str | None
    ) -> str:
        sha = sha256_hex(raw.payload)
        with self.db.transaction() as tx:
            session_id = self._session_of(tx, trial_id)
            seq = append_event(tx, scope=session_id, session_id=session_id, trial_id=trial_id,
                               type_="CAPTURE_COMPLETED",
                               payload={"payload_sha256": sha, "n_bytes": len(raw.payload),
                                        "nonce": raw.nonce}, sample=sample)
            tx.execute(
                "INSERT INTO captures VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                (trial_id, seq, raw.payload, sha, len(raw.payload), str(raw.t_start_mono_ns),
                 str(raw.t_stop_mono_ns), raw.run_id, raw.nonce, prev_payload_sha256,
                 json.dumps(raw.source_meta, sort_keys=True)),
            )
            self._set_state(tx, trial_id, TrialState.CAPTURED)
        self.faults.point("after_capture_stored")
        return sha

    # -- T3b QC over the stored bytes ------------------------------------------------------

    def store_qc(
        self,
        sample: ClockSample,
        trial_id: str,
        *,
        verdict: str,
        qc: dict[str, object],
        parser_version: str,
        qc_version: str,
    ) -> None:
        qc_json = json.dumps(qc, sort_keys=True)
        with self.db.transaction() as tx:
            session_id = self._session_of(tx, trial_id)
            seq = append_event(tx, scope=session_id, session_id=session_id, trial_id=trial_id,
                               type_="QC_EVALUATED",
                               payload={"verdict": verdict,
                                        "qc_sha256": sha256_hex(qc_json.encode("utf-8"))},
                               sample=sample)
            tx.execute("INSERT INTO capture_qc VALUES (?,?,?,?,?,?)",
                       (trial_id, seq, parser_version, qc_version, verdict, qc_json))
            if verdict != "pass":
                append_event(tx, scope=session_id, session_id=session_id, trial_id=trial_id,
                             type_="TRIAL_VOIDED", payload={"reason": "qc_failed"}, sample=sample)
                tx.execute("UPDATE trials SET state = ?, void_reason = ? WHERE id = ?",
                           (TrialState.VOID_PRE_COMMIT.value, "qc_failed", trial_id))
        self.faults.point("after_qc")

    # -- T4 prediction -----------------------------------------------------------------------

    def store_prediction(
        self,
        sample: ClockSample,
        trial_id: str,
        *,
        features: list[int],
        label: Label,
        score_fixed: int,
        model_sha256: str,
    ) -> None:
        features_sha = H(features)
        with self.db.transaction() as tx:
            session_id = self._session_of(tx, trial_id)
            seq = append_event(tx, scope=session_id, session_id=session_id, trial_id=trial_id,
                               type_="PREDICTION_MADE",
                               payload={"features_sha256": features_sha,
                                        "model_sha256": model_sha256}, sample=sample)
            tx.execute("INSERT INTO features VALUES (?,?,?,?)",
                       (trial_id, seq, canonical(features), features_sha))
            tx.execute("INSERT INTO predictions VALUES (?,?,?,?,?)",
                       (trial_id, seq, label, str(score_fixed), model_sha256))
            self._set_state(tx, trial_id, TrialState.PREDICTED)
        self.faults.point("after_prediction")

    # -- T5 commit ----------------------------------------------------------------------------

    def commit(self, sample: ClockSample, trial_id: str, protocol_sha256: str | None) -> str:
        self.faults.point("before_commit")
        conn = self.db.conn
        row = conn.execute(
            "SELECT t.session_id, p.label, p.score_fixed, p.model_sha256, f.sha256 AS fsha, "
            "c.payload_sha256 FROM trials t JOIN predictions p ON p.trial_id = t.id "
            "JOIN features f ON f.trial_id = t.id JOIN captures c ON c.trial_id = t.id "
            "WHERE t.id = ? AND t.state = 'PREDICTED'",
            (trial_id,),
        ).fetchone()
        if row is None:
            raise StoreError("trial is not in state PREDICTED")
        record = {
            "trial": trial_id,
            "session": row["session_id"],
            "label": row["label"],
            "score_fixed": row["score_fixed"],
            "payload_sha256": row["payload_sha256"],
            "features_sha256": row["fsha"],
            "model_sha256": row["model_sha256"],
            "protocol_sha256": protocol_sha256,
            "salt": secrets.token_hex(16),
            "run": sample.run_id,
            "t_wall": sample.utc,
            "t_mono": str(sample.mono_ns),
        }
        commit_hash = H(record)
        with self.db.transaction() as tx:
            seq = append_event(tx, scope=row["session_id"], session_id=row["session_id"],
                               trial_id=trial_id, type_="COMMITTED",
                               payload={"commit_hash": commit_hash}, sample=sample)
            self.faults.point("mid_commit_tx")
            tx.execute("INSERT INTO commitments VALUES (?,?,?,?,?)",
                       (trial_id, seq, commit_hash, record["salt"], canonical(record)))
            self._set_state(tx, trial_id, TrialState.COMMITTED)
        self.faults.point("after_commit")
        return commit_hash

    # -- T7 outcome --------------------------------------------------------------------------

    def store_outcome(
        self,
        sample: ClockSample,
        trial_id: str,
        sealed: SealedOutcome,
        *,
        t_commit_returned_ns: int,
        t_draw_ns: int,
    ) -> None:
        value = vault.open_sealed(sealed)
        record = {
            "trial": trial_id,
            "value": value,
            "salt": secrets.token_hex(16),
            "run": sample.run_id,
            "t_commit_returned_mono_ns": str(t_commit_returned_ns),
            "t_draw_mono_ns": str(t_draw_ns),
        }
        record_hash = H(record)
        with self.db.transaction() as tx:
            session_id = self._session_of(tx, trial_id)
            seq = append_event(tx, scope=session_id, session_id=session_id, trial_id=trial_id,
                               type_="OUTCOME_GENERATED",
                               payload={"outcome_record_hash": record_hash,
                                        "commit_to_draw_ns": str(t_draw_ns - t_commit_returned_ns)},
                               sample=sample)
            self.faults.point("mid_outcome_tx")
            tx.execute("INSERT INTO outcomes VALUES (?,?,?,?,?,?,?,?)",
                       (trial_id, seq, value, record["salt"], canonical(record),
                        str(t_commit_returned_ns), str(t_draw_ns), sample.run_id))
            self._set_state(tx, trial_id, TrialState.OUTCOME_GENERATED)
        self.faults.point("after_outcome_persisted")

    # -- T8 reveal (idempotent) ----------------------------------------------------------------

    def reveal(self, sample: ClockSample, trial_id: str) -> RevealResult:
        with self.db.transaction() as tx:
            state = self._state_of(tx, trial_id)
            if state is TrialState.REVEALED:
                label, value = vault.read_label_and_outcome(tx, trial_id)
                row = tx.execute("SELECT hit FROM reveals WHERE trial_id = ?",
                                 (trial_id,)).fetchone()
                rec = tx.execute("SELECT recovered_reveal FROM trials WHERE id = ?",
                                 (trial_id,)).fetchone()
                return RevealResult(trial_id, label, value, bool(row[0]), bool(rec[0]))
            if state is not TrialState.OUTCOME_GENERATED:
                raise StoreError(f"cannot reveal a trial in state {state.value}")
            label, value = vault.read_label_and_outcome(tx, trial_id)
            outcome_run = tx.execute("SELECT run_id FROM outcomes WHERE trial_id = ?",
                                     (trial_id,)).fetchone()[0]
            recovered = outcome_run != sample.run_id
            hit = label == value
            rh = H({"trial": trial_id, "hit": hit, "recovered_reveal": recovered})
            session_id = self._session_of(tx, trial_id)
            seq = append_event(tx, scope=session_id, session_id=session_id, trial_id=trial_id,
                               type_="TRIAL_REVEALED",
                               payload={"reveal_hash": rh, "hit": hit,
                                        "recovered_reveal": recovered}, sample=sample)
            tx.execute("INSERT INTO reveals VALUES (?,?,?,?)",
                       (trial_id, seq, int(hit), sample.run_id))
            tx.execute("UPDATE trials SET state = ?, recovered_reveal = ? WHERE id = ?",
                       (TrialState.REVEALED.value, int(recovered), trial_id))
        self.faults.point("after_reveal")
        return RevealResult(trial_id, label, value, hit, recovered)

    # -- terminal failure states ------------------------------------------------------------

    def void(self, sample: ClockSample, trial_id: str, reason: str) -> None:
        with self.db.transaction() as tx:
            if self._state_of(tx, trial_id) not in PRE_COMMIT_STATES:
                raise StoreError("only trials before commitment can be voided")
            session_id = self._session_of(tx, trial_id)
            append_event(tx, scope=session_id, session_id=session_id, trial_id=trial_id,
                         type_="TRIAL_VOIDED", payload={"reason": reason}, sample=sample)
            tx.execute("UPDATE trials SET state = ?, void_reason = ? WHERE id = ?",
                       (TrialState.VOID_PRE_COMMIT.value, reason, trial_id))

    def interrupt(self, sample: ClockSample, trial_id: str, reason: str) -> None:
        with self.db.transaction() as tx:
            if self._state_of(tx, trial_id) is not TrialState.COMMITTED:
                raise StoreError("only committed trials without an outcome can be interrupted")
            session_id = self._session_of(tx, trial_id)
            append_event(tx, scope=session_id, session_id=session_id, trial_id=trial_id,
                         type_="TRIAL_INTERRUPTED", payload={"reason": reason}, sample=sample)
            tx.execute("UPDATE trials SET state = ?, interruption_reason = ? WHERE id = ?",
                       (TrialState.INTERRUPTED_POST_COMMIT.value, reason, trial_id))

    # -- queries -------------------------------------------------------------------------------

    def trial(self, trial_id: str) -> TrialRow:
        row = self.db.conn.execute(
            "SELECT id, session_id, idx, state, void_reason, interruption_reason, "
            "recovered_reveal FROM trials WHERE id = ?", (trial_id,)
        ).fetchone()
        if row is None:
            raise StoreError("unknown trial")
        return TrialRow(row["id"], row["session_id"], row["idx"], TrialState(row["state"]),
                        row["void_reason"], row["interruption_reason"],
                        bool(row["recovered_reveal"]))

    def non_terminal_trials(self) -> list[TrialRow]:
        rows = self.db.conn.execute(
            "SELECT id FROM trials WHERE state NOT IN ('REVEALED', 'VOID_PRE_COMMIT', "
            "'INTERRUPTED_POST_COMMIT') ORDER BY created_seq"
        ).fetchall()
        return [self.trial(r["id"]) for r in rows]

    def last_payload_sha256(self, session_id: str) -> str | None:
        row = self.db.conn.execute(
            "SELECT c.payload_sha256 FROM captures c JOIN trials t ON t.id = c.trial_id "
            "WHERE t.session_id = ? ORDER BY c.event_seq DESC LIMIT 1", (session_id,)
        ).fetchone()
        return row[0] if row else None

    def attempts(self, session_id: str) -> int:
        return int(self.db.conn.execute("SELECT COUNT(*) FROM trials WHERE session_id = ?",
                                        (session_id,)).fetchone()[0])

    def commit_hash(self, trial_id: str) -> str | None:
        row = self.db.conn.execute("SELECT commit_hash FROM commitments WHERE trial_id = ?",
                                   (trial_id,)).fetchone()
        return row[0] if row else None

    # -- helpers -------------------------------------------------------------------------------

    @staticmethod
    def _session_of(tx: Any, trial_id: str) -> str:
        row = tx.execute("SELECT session_id FROM trials WHERE id = ?", (trial_id,)).fetchone()
        if row is None:
            raise StoreError("unknown trial")
        return str(row[0])

    @staticmethod
    def _state_of(tx: Any, trial_id: str) -> TrialState:
        row = tx.execute("SELECT state FROM trials WHERE id = ?", (trial_id,)).fetchone()
        if row is None:
            raise StoreError("unknown trial")
        return TrialState(row[0])

    @staticmethod
    def _set_state(tx: Any, trial_id: str, state: TrialState) -> None:
        tx.execute("UPDATE trials SET state = ? WHERE id = ?", (state.value, trial_id))
