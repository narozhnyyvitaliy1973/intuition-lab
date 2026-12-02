from __future__ import annotations

import json
import pickle

import pytest

from intuition_lab.core.sealed import VAULT_TOKEN, SealedOutcome
from intuition_lab.rng.generator import CsprngGenerator


@pytest.mark.parametrize("value", ["RED", "BLACK"])
def test_sealed_outcome_never_reveals_value(value: str) -> None:
    sealed = SealedOutcome(value)  # type: ignore[arg-type]
    for text in (repr(sealed), str(sealed), f"{sealed}", f"{sealed!r}", format(sealed)):
        assert value not in text
    with pytest.raises(TypeError):
        json.dumps(sealed)
    with pytest.raises(TypeError):
        pickle.dumps(sealed)
    with pytest.raises(PermissionError):
        sealed.unwrap(object())
    assert sealed.unwrap(VAULT_TOKEN) == value


def test_generator_mapping_is_exact() -> None:
    assert CsprngGenerator(lambda: 0).draw().unwrap(VAULT_TOKEN) == "RED"
    assert CsprngGenerator(lambda: 1).draw().unwrap(VAULT_TOKEN) == "BLACK"
    with pytest.raises(ValueError):
        CsprngGenerator(lambda: 2).draw()


def test_default_generator_produces_both_values() -> None:
    generator = CsprngGenerator()
    seen = {generator.draw().unwrap(VAULT_TOKEN) for _ in range(200)}
    assert seen == {"RED", "BLACK"}
