"""Startup recovery (design section 4.4, requirement 4.6).

This module has no access to any random source and cannot create an outcome:
* before commitment            -> VOID_PRE_COMMIT (reason "crash")
* committed, no stored outcome -> INTERRUPTED_POST_COMMIT (reason "crash")
* outcome stored, not revealed -> unchanged; revealed later with `recovered_reveal = true`
"""

from __future__ import annotations

from dataclasses import dataclass, field

from ..core.ports import TrialStorePort
from ..core.types import PRE_COMMIT_STATES, ClockSample, TrialState


@dataclass(slots=True)
class RecoveryReport:
    voided: list[str] = field(default_factory=list)
    interrupted: list[str] = field(default_factory=list)
    pending_reveal: list[str] = field(default_factory=list)


def recover(store: TrialStorePort, sample: ClockSample) -> RecoveryReport:
    report = RecoveryReport()
    for trial in store.non_terminal_trials():
        if trial.state in PRE_COMMIT_STATES:
            store.void(sample, trial.id, "crash")
            report.voided.append(trial.id)
        elif trial.state is TrialState.COMMITTED:
            store.interrupt(sample, trial.id, "crash")
            report.interrupted.append(trial.id)
        elif trial.state is TrialState.OUTCOME_GENERATED:
            report.pending_reveal.append(trial.id)
    return report
