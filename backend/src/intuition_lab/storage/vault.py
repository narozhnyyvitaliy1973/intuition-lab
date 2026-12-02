"""Outcome vault: the only code that opens a `SealedOutcome` or reads outcomes and labels for a
non-revealed trial (design section 5.4). The architecture test restricts its importers.
"""

from __future__ import annotations

import sqlite3

from ..core.sealed import VAULT_TOKEN, SealedOutcome
from ..core.types import Label


def open_sealed(sealed: SealedOutcome) -> Label:
    return sealed.unwrap(VAULT_TOKEN)


def read_label_and_outcome(tx: sqlite3.Connection, trial_id: str) -> tuple[Label, Label]:
    """Used only inside the reveal transaction."""
    row = tx.execute(
        "SELECT p.label, o.value FROM predictions p JOIN outcomes o ON o.trial_id = p.trial_id "
        "WHERE p.trial_id = ?",
        (trial_id,),
    ).fetchone()
    if row is None:
        raise LookupError("no prediction/outcome for trial")
    label: Label = row[0]
    value: Label = row[1]
    return label, value
