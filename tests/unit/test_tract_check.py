from __future__ import annotations

import json
from pathlib import Path

from intuition_lab.cli import main
from intuition_lab.tract import assess


def test_three_stage_check_on_fake_transport(tmp_path: Path) -> None:
    for stage in (1, 2, 3):
        code = main(["device", "tract", "--fake", "--session", "t", "--stage", str(stage),
                     "--captures", "2", "--capture-seconds", "4", "--out", str(tmp_path)])
        assert code == 0
    session = tmp_path / "tract-t"
    stage_dirs = sorted(p for p in session.iterdir() if p.is_dir())
    assert [p.name for p in stage_dirs] == [
        "stage1_electrodes_off", "stage2_electrodes_on_still", "stage3_electrodes_on_moving"]
    for d in stage_dirs:
        assert len(list(d.glob("cap*.raw"))) == 2 and (d / "plot.svg").is_file()
        summary = json.loads((d / "stage_summary.json").read_text(encoding="utf-8"))
        assert summary["transport_problems"] == []
        assert len(summary["gaps_between_captures_s"]) == 1
        assert summary["gaps_between_captures_s"][0] > 0
    assert main(["device", "tract-report", "--session", "t", "--out", str(tmp_path)]) == 0
    assert "gap" in (session / "comparison.svg").read_text(encoding="utf-8")
    report = json.loads((session / "report.json").read_text(encoding="utf-8"))
    assert report["assessment"]["transport_problems"] == []
    settled = json.loads((stage_dirs[1] / "stage_summary.json").read_text(encoding="utf-8"))
    assert settled["settle_seconds_before_recording"] == 0.0


def test_settling_recorded_separately_and_excluded(tmp_path: Path) -> None:
    code = main(["device", "tract", "--fake", "--session", "s", "--stage", "2", "--captures",
                 "2", "--capture-seconds", "4", "--settle-seconds", "8", "--out", str(tmp_path)])
    assert code == 0
    stage_dir = tmp_path / "tract-s" / "stage2_electrodes_on_still"
    assert len(list((stage_dir / "settle").glob("cap*.raw"))) == 2
    assert (stage_dir / "settle" / "plot.svg").is_file()
    summary = json.loads((stage_dir / "stage_summary.json").read_text(encoding="utf-8"))
    assert summary["captures"] == 2 and summary["settle_captures_recorded_separately"] == 2
    # the stale-buffer chain continues from the settling captures into the stage captures
    first = json.loads(next(stage_dir.glob("cap01_*.json")).read_text(encoding="utf-8"))
    assert first["prev_payload_sha256"] is not None
    assert first["recorded_order"] == 3


def test_stage_cannot_be_overwritten(tmp_path: Path) -> None:
    args = ["device", "tract", "--fake", "--session", "t", "--stage", "1", "--captures", "1",
            "--capture-seconds", "2", "--out", str(tmp_path)]
    assert main(args) == 0
    assert main(args) != 0


def _s(mean: float, sd: float, rng: int, at4095: float = 0.0, problems: list[str] | None = None
       ) -> dict[str, object]:
    return {"mean": mean, "sd": sd, "range": rng, "fraction_at_4095": at4095,
            "transport_problems": problems or []}


def test_assessment_rules() -> None:
    ok = assess({1: _s(4095, 0, 0, 1.0), 2: _s(2900, 5, 30), 3: _s(2800, 60, 300)})
    assert ok["verdict"] == "device works"
    limited = assess({1: _s(4095, 0, 0, 1.0), 2: _s(2900, 5, 30), 3: _s(2900, 6, 32)})
    assert limited["verdict"] == "device works with limitations"
    broken = assess({1: _s(2900, 5, 30), 2: _s(2900, 5, 30), 3: _s(2900, 5, 30)})
    assert broken["verdict"] == "fault detected"
    transport = assess({1: _s(4095, 0, 0, 1.0, ["stale buffer"]), 2: _s(2900, 5, 30),
                        3: _s(2800, 60, 300)})
    assert transport["verdict"] == "fault detected"
