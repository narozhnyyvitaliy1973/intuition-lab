"""Model registry: candidate/frozen JSON artifacts and the active model pointer."""

from __future__ import annotations

import json
import uuid
from typing import Any

from ..core.canonical import H, canonical
from ..core.types import ClockSample
from .chain import GLOBAL_SCOPE, append_event
from .db import Database


def add_model(db: Database, sample: ClockSample, artifact: dict[str, Any]) -> str:
    model_id = f"m-{uuid.uuid4().hex[:12]}"
    sha = H(artifact)
    with db.transaction() as tx:
        seq = append_event(tx, scope=GLOBAL_SCOPE, session_id=None, trial_id=None,
                           type_="MODEL_CREATED",
                           payload={"model": model_id, "family": artifact["family"],
                                    "sha256": sha}, sample=sample)
        tx.execute("INSERT INTO models (id, family, status, artifact_json, sha256, created_seq) "
                   "VALUES (?,?,?,?,?,?)",
                   (model_id, artifact["family"], "candidate", canonical(artifact), sha, seq))
    return model_id


def freeze_model(db: Database, sample: ClockSample, model_id: str) -> None:
    with db.transaction() as tx:
        row = tx.execute("SELECT status, sha256 FROM models WHERE id = ?", (model_id,)).fetchone()
        if row is None:
            raise LookupError("unknown model")
        if row["status"] == "frozen":
            return
        seq = append_event(tx, scope=GLOBAL_SCOPE, session_id=None, trial_id=None,
                           type_="MODEL_FROZEN", payload={"model": model_id,
                                                          "sha256": row["sha256"]},
                           sample=sample)
        tx.execute("UPDATE models SET status = 'frozen', frozen_seq = ? WHERE id = ?",
                   (seq, model_id))


def set_active(db: Database, model_id: str) -> None:
    with db.transaction() as tx:
        if tx.execute("SELECT 1 FROM models WHERE id = ?", (model_id,)).fetchone() is None:
            raise LookupError("unknown model")
        tx.execute("INSERT OR REPLACE INTO meta (key, value) VALUES ('active_model_id', ?)",
                   (model_id,))


def active_model_id(db: Database) -> str | None:
    row = db.conn.execute("SELECT value FROM meta WHERE key = 'active_model_id'").fetchone()
    return row[0] if row else None


def get_model(db: Database, model_id: str) -> dict[str, Any]:
    row = db.conn.execute("SELECT * FROM models WHERE id = ?", (model_id,)).fetchone()
    if row is None:
        raise LookupError("unknown model")
    return {"id": row["id"], "family": row["family"], "status": row["status"],
            "sha256": row["sha256"], "artifact": json.loads(row["artifact_json"]),
            "created_seq": row["created_seq"], "frozen_seq": row["frozen_seq"]}


def list_models(db: Database) -> list[dict[str, Any]]:
    rows = db.conn.execute("SELECT id FROM models ORDER BY created_seq").fetchall()
    return [get_model(db, r[0]) for r in rows]
