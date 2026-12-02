from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest
from hypothesis import given
from hypothesis import strategies as st

from intuition_lab.core.canonical import (
    MAX_SAFE_INT,
    CanonicalError,
    H,
    canonical,
    is_canonical,
    parse,
)

GOLDEN = json.loads(
    (Path(__file__).resolve().parents[1] / "golden" / "canonical_v1.json").read_text("ascii")
)


@pytest.mark.parametrize("case", GOLDEN["valid"], ids=lambda c: c["name"])
def test_golden_valid(case: dict[str, str]) -> None:
    value = parse(case["value_json"])
    assert canonical(value) == case["canonical"]
    assert H(value) == case["sha256"]
    assert is_canonical(case["canonical"])


@pytest.mark.parametrize("case", GOLDEN["invalid"], ids=lambda c: c["name"])
def test_golden_invalid(case: dict[str, str]) -> None:
    assert not is_canonical(case["text"])


def test_specific_escapes() -> None:
    assert canonical("\x7f") == '"\\u007f"'
    assert canonical("\u2028") == '"\\u2028"'
    assert canonical("\U0001f600") == '"\\ud83d\\ude00"'
    assert canonical("é") == '"\\u00e9"'
    assert canonical("/") == '"/"'
    assert canonical({"b": 1, "a": [True, None]}) == '{"a":[true,null],"b":1}'


@pytest.mark.parametrize(
    "bad",
    [1.5, float("nan"), MAX_SAFE_INT + 1, -MAX_SAFE_INT - 1, "\ud800", {"é": 1}, {1: 2}, b"x"],
)
def test_rejections(bad: Any) -> None:
    with pytest.raises(CanonicalError):
        canonical(bad)


json_values = st.recursive(
    st.none()
    | st.booleans()
    | st.integers(-MAX_SAFE_INT, MAX_SAFE_INT)
    | st.text(alphabet=st.characters(exclude_categories=("Cs",))),
    lambda children: st.lists(children, max_size=5)
    | st.dictionaries(st.text(alphabet=st.characters(min_codepoint=0x20, max_codepoint=0x7E)),
                      children, max_size=5),
    max_leaves=20,
)


@given(json_values)
def test_properties(value: Any) -> None:
    text = canonical(value)
    assert text.isascii()
    assert parse(text) == value
    assert is_canonical(text)
    assert canonical(parse(text)) == text


@given(st.dictionaries(st.text(st.characters(min_codepoint=0x20, max_codepoint=0x7E)),
                       st.integers(0, 9), min_size=2, max_size=8))
def test_key_order_independent_of_insertion(d: dict[str, int]) -> None:
    reversed_d = dict(reversed(list(d.items())))
    assert canonical(d) == canonical(reversed_d)
