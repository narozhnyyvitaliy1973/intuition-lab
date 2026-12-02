from __future__ import annotations

from intuition_lab.signal.payload import Row, build_payload, parse_payload
from intuition_lab.signal.quality import CaptureMeta, QcParams, evaluate_qc

PARAMS = QcParams(n_samples=300, nominal_rate_hz=50)
SEC = 1_000_000_000


def _payload(n: int, marker: int = 9, values: list[int] | None = None) -> bytes:
    vals = values or [2000 + (i % 7) for i in range(n)]
    return build_payload([Row(ms=20 * i, value=vals[i], marker=marker) for i in range(n)])


def _meta(
    payload: bytes, *, seconds: float = 6.5, nonce: int | None = 9, prev: str | None = None
) -> CaptureMeta:
    from intuition_lab.core.hashing import sha256_hex

    return CaptureMeta(
        payload_sha256=sha256_hex(payload),
        prev_payload_sha256=prev,
        nonce=nonce,
        t_start_mono_ns=0,
        t_stop_mono_ns=round(seconds * SEC),
    )


def _qc(payload: bytes, **kw: object):  # type: ignore[no-untyped-def]
    return evaluate_qc(parse_payload(payload), _meta(payload, **kw), PARAMS)  # type: ignore[arg-type]


def test_good_capture_passes() -> None:
    payload = _payload(325)  # 6.5 s at 50 Hz
    result = _qc(payload)
    assert result.verdict == "pass", result.reasons
    assert result.metrics["n_window"] == 300


def test_too_short() -> None:
    assert "too_few_rows" in _qc(_payload(120), seconds=2.4).reasons


def test_rate_out_of_range() -> None:
    assert "rate_out_of_range" in _qc(_payload(325), seconds=9.0).reasons


def test_nonce_mismatch_detects_stale_or_lost_marker() -> None:
    payload = _payload(325, marker=0)
    assert "nonce_fraction_low" in _qc(payload).reasons


def test_missing_nonce() -> None:
    assert "no_nonce" in _qc(_payload(325), nonce=None).reasons


def test_stale_payload_hash() -> None:
    from intuition_lab.core.hashing import sha256_hex

    payload = _payload(325)
    assert "stale_payload" in _qc(payload, prev=sha256_hex(payload)).reasons


def test_constant_window_is_warning_but_no_contact_fails() -> None:
    still = _qc(_payload(325, values=[1500] * 325))
    assert still.verdict == "pass" and "constant_window" in still.warnings
    off = _qc(_payload(325, values=[2] * 325))
    assert off.verdict == "fail" and "no_contact" in off.reasons


def test_long_flat_run_is_only_a_warning() -> None:
    values = [2879] * 250 + [2847] * 75  # coarse steps, as seen on the real device
    result = _qc(_payload(325, values=values))
    assert result.verdict == "pass", result.reasons
    assert result.warnings == ("low_variability",)
    assert result.metrics["distinct_values"] == 2


def test_constant_window_judged_on_first_n_rows() -> None:
    values = [1500] * 300 + [1501] * 25
    assert "constant_window" in _qc(_payload(325, values=values)).warnings


def test_no_warning_for_varying_signal() -> None:
    assert _qc(_payload(325)).warnings == ()


def test_saturation_run() -> None:
    saturated = _payload(325, values=[4095] * 20 + [2000 + i % 5 for i in range(305)])
    assert "saturation_run" in _qc(saturated).reasons


def test_malformed_lines_fail() -> None:
    payload = _payload(325) + b"broken\n"
    assert "malformed_lines" in _qc(payload).reasons


def test_bad_timing() -> None:
    assert "bad_timing" in _qc(_payload(325), seconds=0).reasons


def test_qc_is_reproducible_from_bytes_and_metadata() -> None:
    payload = _payload(325)
    first = _qc(payload).to_dict()
    second = _qc(payload).to_dict()
    assert first == second
