from __future__ import annotations

from hypothesis import given
from hypothesis import strategies as st

from intuition_lab.signal.payload import Row, build_payload, parse_payload
from intuition_lab.signal.window import extract_window

rows_strategy = st.lists(
    st.builds(
        Row,
        ms=st.integers(0, 10**9),
        value=st.integers(0, 4095),
        marker=st.integers(0, 255),
    ),
    max_size=80,
)


def test_parses_valid_lines() -> None:
    parsed = parse_payload(b"0;2000;7\n20;2001;7\n40;1999;7\n")
    assert [r.value for r in parsed.rows] == [2000, 2001, 1999]
    assert parsed.malformed_count == 0
    assert parsed.nominal_ok


def test_counts_malformed_lines_never_drops_silently() -> None:
    parsed = parse_payload(b"0;1;1\ngarbage\n\n40;3;1\n1;2\n60;4;300\n")
    assert len(parsed.rows) == 2
    # "garbage", the empty line, "1;2" and marker 300 (> uint8) are all counted
    assert parsed.malformed_count == 4


def test_empty_payload() -> None:
    parsed = parse_payload(b"")
    assert parsed.rows == () and parsed.malformed_count == 0 and parsed.nominal_ok


def test_crlf_and_missing_final_newline() -> None:
    parsed = parse_payload(b"0;5;1\r\n20;6;1")
    assert [r.value for r in parsed.rows] == [5, 6]
    assert parsed.malformed_count == 0


def test_nominal_timing_detection() -> None:
    assert not parse_payload(b"0;5;1\n21;6;1\n").nominal_ok


@given(rows_strategy)
def test_round_trip(rows: list[Row]) -> None:
    parsed = parse_payload(build_payload(rows))
    assert list(parsed.rows) == rows
    assert parsed.malformed_count == 0


JUNK = st.sampled_from([b"x", b"1;2", b";;", b"a;b;c", b"-1;2;3", b"1;2;3;4", b"0;1;256"])


@given(rows_strategy, st.lists(JUNK, max_size=10))
def test_malformed_always_counted(rows: list[Row], junk: list[bytes]) -> None:
    payload = build_payload(rows) + b"".join(j + b"\n" for j in junk)
    parsed = parse_payload(payload)
    assert len(parsed.rows) == len(rows)
    assert parsed.malformed_count == len(junk)


def test_window_is_first_n_rows_and_ignores_extras() -> None:
    rows = [Row(ms=20 * i, value=i, marker=1) for i in range(10)]
    parsed = parse_payload(build_payload(rows))
    window = extract_window(parsed, n_samples=6, baseline_n=2, rate_hz=50)
    assert window is not None and window.samples == (0, 1, 2, 3, 4, 5)
    assert extract_window(parsed, n_samples=11, baseline_n=2, rate_hz=50) is None
