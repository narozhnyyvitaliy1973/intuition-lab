from __future__ import annotations

import asyncio
import json
from pathlib import Path

import pytest

from intuition_lab.cli import main
from intuition_lab.core.clock import VirtualClock
from intuition_lab.devices.esp32.adapter import Esp32Source
from intuition_lab.devices.esp32.config import Esp32Config
from intuition_lab.devices.esp32.fake import FakeEsp32Transport
from intuition_lab.validation import (
    Segment,
    analyze_bits,
    analyze_reaction,
    assess_bits,
    record_reaction,
    render_svg,
)


def _fake_captures(out: Path, count: int = 2) -> None:
    code = main(["device", "capture", "--fake", "--count", str(count), "--out", str(out)])
    assert code == 0


def test_reprocess_does_not_modify_originals(tmp_path: Path) -> None:
    src = tmp_path / "captures"
    _fake_captures(src)
    before = {p.name: p.read_bytes() for p in src.iterdir()}
    out = tmp_path / "reprocessed"
    assert main(["device", "reprocess", "--folder", str(src), "--out", str(out)]) == 0
    assert {p.name: p.read_bytes() for p in src.iterdir()} == before
    summary = json.loads(next(out.glob("reprocess_qc_*.json")).read_text(encoding="utf-8"))
    assert summary["originals_modified"] is False
    assert len(summary["results"]) == 2
    assert all(r["reprocessed_qc"]["verdict"] == "pass" for r in summary["results"])


def test_reprocess_detects_tampered_payload(tmp_path: Path) -> None:
    src = tmp_path / "captures"
    _fake_captures(src, count=1)
    raw = next(src.glob("*.raw"))
    raw.write_bytes(raw.read_bytes() + b"0;1;1\n")
    out = tmp_path / "reprocessed"
    main(["device", "reprocess", "--folder", str(src), "--out", str(out)])
    summary = json.loads(next(out.glob("*.json")).read_text(encoding="utf-8"))
    assert "error" in summary["results"][0]


def test_bit_analysis_separates_measured_and_hypotheses() -> None:
    coarse = [[2879] * 50 + [2847] * 50 + [2815] * 50]  # low five bits always 11111
    analysis = analyze_bits(coarse)
    assert analysis.distinct_values == 3
    assert analysis.bit_one_fraction[0] == 1.0
    assert analysis.low5_patterns == {"11111": 150}
    assert analysis.nonzero_step_gcd == 32
    assessment = assess_bits(analysis)
    assert any("almost constant" in m for m in assessment["measured"])
    assert any("NOT determined" in h for h in assessment["hypotheses"])
    # no statement claims an effective resolution
    assert not any("effective resolution is" in m for m in assessment["measured"])


def test_bit_analysis_uniform_low_bits() -> None:
    analysis = analyze_bits([list(range(2000, 2512))])
    assert all(0.45 < f < 0.55 for f in analysis.bit_one_fraction[:5])
    assert not any("almost constant" in m for m in assess_bits(analysis)["measured"])


def test_reaction_recording_on_fake_transport() -> None:
    clock = VirtualClock()
    source = Esp32Source(Esp32Config(host="fake"), FakeEsp32Transport(clock=clock), clock)
    plan = [Segment("rest", 4.0), Segment("breath", 4.0, cue_at_s=2.0), Segment("recovery", 4.0)]
    messages: list[str] = []
    segments = asyncio.run(
        record_reaction(source.acquire, clock, plan, beep=lambda _p: None, say=messages.append)
    )
    assert [s["phase"] for s in segments] == ["rest", "breath", "recovery"]
    assert segments[1]["cue_mono_ns"] is not None and segments[0]["cue_mono_ns"] is None
    assert any("DEEP BREATH" in m or "Recording" in m for m in messages)
    analysis = analyze_reaction(segments)
    assert len(analysis["responses"]) == 1  # type: ignore[arg-type]
    svg = render_svg(segments, "test")
    assert svg.startswith("<svg") and "breath cue" in svg and svg.count("<polyline") == 3


@pytest.mark.parametrize("folder_arg", [True])
def test_reaction_cli_fake_writes_outputs(tmp_path: Path, folder_arg: bool) -> None:
    code = main(
        ["device", "reaction", "--fake", "--silent", "--segment-seconds", "4",
         "--out", str(tmp_path)]
    )
    assert code == 0
    session_dir = next(tmp_path.glob("reaction-fake-*"))
    session = json.loads((session_dir / "session.json").read_text(encoding="utf-8"))
    assert session["provenance"] == "simulated" and session["label"] == "not an experiment"
    assert (session_dir / "plot.svg").is_file()
    assert len(list(session_dir.glob("seg*.raw"))) == 11
