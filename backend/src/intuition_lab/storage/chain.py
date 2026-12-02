"""Event log append and hash-chain verification (design sections 3.1 and 4.2.1).

Dependency order is strictly: record -> record hash -> event payload -> event hash -> chain hash.
Records never contain their own seq, event hash or chain hash.
"""

from __future__ import annotations

import hashlib
import sqlite3
from typing import Any

from ..core.canonical import H, canonical, parse
from ..core.types import ClockSample

GLOBAL_SCOPE = "global"

__all__ = ["GLOBAL_SCOPE", "ClockSample", "append_event", "chain_heads", "verify_chain"]


def genesis(scope: str) -> str:
    return hashlib.sha256(f"il-chain:{scope}".encode("ascii")).hexdigest()


def link(prev_chain_hash: str, event_hash: str) -> str:
    return hashlib.sha256(f"{prev_chain_hash}:{event_hash}".encode("ascii")).hexdigest()


def event_hash_of(
    seq: int,
    scope: str,
    session_id: str | None,
    trial_id: str | None,
    type_: str,
    sample: ClockSample,
    payload: dict[str, Any],
) -> str:
    return H(
        {
            "seq": seq,
            "scope": scope,
            "session": session_id,
            "trial": trial_id,
            "type": type_,
            "wall": sample.utc,
            "mono": str(sample.mono_ns),
            "run": sample.run_id,
            "payload": payload,
        }
    )


def append_event(
    tx: sqlite3.Connection,
    *,
    scope: str,
    session_id: str | None,
    trial_id: str | None,
    type_: str,
    payload: dict[str, Any],
    sample: ClockSample,
) -> int:
    """Append one event inside an open write transaction and return its seq."""
    if not tx.in_transaction:
        raise RuntimeError("append_event requires an open transaction")
    seq = int(tx.execute("SELECT COALESCE(MAX(seq), 0) + 1 FROM events").fetchone()[0])
    row = tx.execute(
        "SELECT chain_hash FROM events WHERE scope = ? ORDER BY seq DESC LIMIT 1", (scope,)
    ).fetchone()
    prev = row[0] if row else genesis(scope)
    eh = event_hash_of(seq, scope, session_id, trial_id, type_, sample, payload)
    tx.execute(
        "INSERT INTO events (seq, scope, session_id, trial_id, type, wall_utc, mono_ns, run_id, "
        "payload, event_hash, chain_hash) VALUES (?,?,?,?,?,?,?,?,?,?,?)",
        (seq, scope, session_id, trial_id, type_, sample.utc, str(sample.mono_ns), sample.run_id,
         canonical(payload), eh, link(prev, eh)),
    )
    return seq


def verify_chain(conn: sqlite3.Connection) -> list[str]:
    """Recompute every event hash and chain link. Returns a list of problems (empty = ok)."""
    problems: list[str] = []
    heads: dict[str, str] = {}
    expected_seq = 1
    for row in conn.execute("SELECT * FROM events ORDER BY seq"):
        seq = row["seq"]
        if seq != expected_seq:
            problems.append(f"seq gap before {seq}")
        expected_seq = seq + 1
        payload = parse(row["payload"])
        if canonical(payload) != row["payload"]:
            problems.append(f"seq {seq}: payload not canonical")
        sample = ClockSample(row["wall_utc"], int(row["mono_ns"]), row["run_id"])
        eh = event_hash_of(seq, row["scope"], row["session_id"], row["trial_id"], row["type"],
                           sample, payload)
        if eh != row["event_hash"]:
            problems.append(f"seq {seq}: event hash mismatch")
        prev = heads.get(row["scope"], genesis(row["scope"]))
        if link(prev, row["event_hash"]) != row["chain_hash"]:
            problems.append(f"seq {seq}: chain link mismatch")
        heads[row["scope"]] = row["chain_hash"]
    return problems


def chain_heads(conn: sqlite3.Connection) -> dict[str, str]:
    heads: dict[str, str] = {}
    for row in conn.execute("SELECT scope, chain_hash FROM events ORDER BY seq"):
        heads[row["scope"]] = row["chain_hash"]
    return heads
