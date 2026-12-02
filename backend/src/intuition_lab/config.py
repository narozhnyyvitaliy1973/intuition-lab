"""Settings from environment variables and a git-ignored `.env.local` (design section 15)."""

from __future__ import annotations

import os
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path

from .core.errors import ConfigError


def find_project_root(start: Path | None = None) -> Path:
    """Walk up from `start` to the directory that contains `.kiro` or `backend/pyproject.toml`."""
    here = (start or Path.cwd()).resolve()
    for candidate in (here, *here.parents):
        if (candidate / ".kiro").is_dir() or (candidate / "backend" / "pyproject.toml").is_file():
            return candidate
    return here


def load_env_file(path: Path) -> dict[str, str]:
    """Parse simple `KEY=VALUE` lines. Missing file means no values. Never logs values."""
    values: dict[str, str] = {}
    if not path.is_file():
        return values
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        value = value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
            value = value[1:-1]
        values[key.strip()] = value
    return values


def update_env_file(path: Path, key: str, value: str) -> None:
    """Set `key=value` in a simple env file (created if missing); other lines are kept."""
    lines = path.read_text(encoding="utf-8").splitlines() if path.is_file() else []
    out, done = [], False
    for line in lines:
        if line.strip().startswith(f"{key}="):
            out.append(f"{key}={value}")
            done = True
        else:
            out.append(line)
    if not done:
        out.append(f"{key}={value}")
    path.write_text("\n".join(out) + "\n", encoding="utf-8")


@dataclass(frozen=True, slots=True)
class Settings:
    project_root: Path
    data_dir: Path
    esp32_host: str | None
    esp32_udp_port: int
    esp32_tcp_port: int


def _port(text: str | None, default: int, name: str) -> int:
    if text is None or text == "":
        return default
    try:
        port = int(text)
    except ValueError as exc:
        raise ConfigError(f"{name} must be an integer") from exc
    if not 1 <= port <= 65535:
        raise ConfigError(f"{name} must be between 1 and 65535")
    return port


def load_settings(
    environ: Mapping[str, str] | None = None,
    env_file: Path | None = None,
    project_root: Path | None = None,
) -> Settings:
    """Environment variables override `.env.local`. Pass `env_file` to use a specific file."""
    root = project_root or find_project_root()
    env = dict(os.environ if environ is None else environ)
    file_values = load_env_file(env_file if env_file is not None else root / ".env.local")
    merged = {**file_values, **{k: v for k, v in env.items() if k.startswith("IL_")}}

    data_dir_text = merged.get("IL_DATA_DIR") or ""
    data_dir = Path(data_dir_text) if data_dir_text else root / "data"
    host = merged.get("IL_ESP32_HOST") or None
    return Settings(
        project_root=root,
        data_dir=data_dir,
        esp32_host=host,
        esp32_udp_port=_port(merged.get("IL_ESP32_UDP_PORT"), 4210, "IL_ESP32_UDP_PORT"),
        esp32_tcp_port=_port(merged.get("IL_ESP32_TCP_PORT"), 12345, "IL_ESP32_TCP_PORT"),
    )
