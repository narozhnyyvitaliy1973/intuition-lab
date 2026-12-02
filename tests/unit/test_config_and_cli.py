from __future__ import annotations

import json
from pathlib import Path

import pytest

from intuition_lab.cli import main
from intuition_lab.config import load_settings
from intuition_lab.core.errors import ConfigError
from intuition_lab.core.hashing import sha256_hex

Capture = pytest.CaptureFixture[str]


def test_settings_from_env_file_and_override(tmp_path: Path) -> None:
    env = tmp_path / ".env.local"
    env.write_text("IL_ESP32_HOST=device-a\nIL_ESP32_UDP_PORT=4210\n# note\n", encoding="utf-8")
    s = load_settings(environ={}, env_file=env, project_root=tmp_path)
    assert s.esp32_host == "device-a" and s.esp32_udp_port == 4210
    assert s.data_dir == tmp_path / "data"
    s2 = load_settings(environ={"IL_ESP32_HOST": "device-b"}, env_file=env, project_root=tmp_path)
    assert s2.esp32_host == "device-b"


def test_bad_port_rejected(tmp_path: Path) -> None:
    with pytest.raises(ConfigError):
        load_settings(
            environ={"IL_ESP32_TCP_PORT": "abc"},
            env_file=tmp_path / "none",
            project_root=tmp_path,
        )


def test_version(capsys: Capture) -> None:
    with pytest.raises(SystemExit):
        main(["--version"])
    assert "intuition-lab" in capsys.readouterr().out


def test_self_test_without_host_is_config_error(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: Capture
) -> None:
    monkeypatch.delenv("IL_ESP32_HOST", raising=False)
    args = ["device", "self-test", "--env-file", str(tmp_path / "missing.env")]
    code = main([*args, "--out", str(tmp_path / "out")])
    assert code == 3
    assert "IL_ESP32_HOST" in capsys.readouterr().out


def test_unreachable_device_is_device_error(tmp_path: Path, capsys: Capture) -> None:
    # Port 9 on the loopback interface: nothing listens, so the TCP connect is refused.
    env = tmp_path / "x.env"
    env.write_text("IL_ESP32_HOST=127.0.0.1\nIL_ESP32_TCP_PORT=9\n", encoding="utf-8")
    code = main(
        ["device", "self-test", "--seconds", "0.2", "--env-file", str(env),
         "--out", str(tmp_path / "out")]
    )
    text = capsys.readouterr().out
    assert code == 2, text
    assert "DEVICE ERROR" in text and "127.0.0.1" not in text


def test_fake_capture_saves_raw_and_metadata(tmp_path: Path, capsys: Capture) -> None:
    out = tmp_path / "captures"
    code = main(
        ["device", "capture", "--fake", "--count", "2", "--seconds", "6", "--out", str(out)]
    )
    text = capsys.readouterr().out
    assert code == 0, text
    assert "FAKE TRANSPORT" in text and "REAL ESP32" not in text
    raws = sorted(out.glob("*.raw"))
    metas = sorted(out.glob("*.json"))
    assert len(raws) == 2 and len(metas) == 2
    first = json.loads(metas[0].read_text(encoding="utf-8"))
    second = json.loads(metas[1].read_text(encoding="utf-8"))
    assert first["provenance"] == "simulated" and first["transport"] == "fake"
    assert first["qc"]["verdict"] == "pass"
    assert sha256_hex(raws[0].read_bytes()) == first["payload_sha256"]
    assert second["prev_payload_sha256"] == first["payload_sha256"]
    assert second["nonce"] != first["nonce"]
    assert "host" not in json.dumps(first).lower()


def test_scan_secrets_on_project_is_clean(capsys: Capture) -> None:
    root = Path(__file__).resolve().parents[2]
    assert main(["scan-secrets", "--root", str(root)]) == 0, capsys.readouterr().out


def test_showcase_guard(tmp_path: Path) -> None:
    dist = tmp_path / "dist"
    dist.mkdir()
    (dist / "app.js").write_text("console.log('ok')", encoding="utf-8")
    assert main(["showcase-guard", "--dist", str(dist)]) == 0
    (dist / "lab.js").write_text("const x='IL_LAB_ONLY'", encoding="utf-8")
    assert main(["showcase-guard", "--dist", str(dist)]) == 1
