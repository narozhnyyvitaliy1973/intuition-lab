"""Parser for the device text payload: lines of `ms;value;marker` (design section 6.4).

Pure and deterministic. Malformed lines are counted, never silently dropped.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

PARSER_VERSION = "1"
NOMINAL_INTERVAL_MS = 20
_LINE = re.compile(rb"[0-9]{1,10};[0-9]{1,10};[0-9]{1,10}")


@dataclass(frozen=True, slots=True)
class Row:
    ms: int
    value: int
    marker: int


@dataclass(frozen=True, slots=True)
class ParsedCapture:
    rows: tuple[Row, ...]
    malformed_count: int
    nominal_ok: bool


def parse_payload(payload: bytes, interval_ms: int = NOMINAL_INTERVAL_MS) -> ParsedCapture:
    """Parse the complete payload. Valid lines become rows in order."""
    lines = payload.split(b"\n")
    if lines and lines[-1] == b"":
        lines.pop()  # the final newline terminates the last line

    rows: list[Row] = []
    malformed = 0
    for raw in lines:
        line = raw[:-1] if raw.endswith(b"\r") else raw
        if _LINE.fullmatch(line) is None:
            malformed += 1
            continue
        ms_text, value_text, marker_text = line.split(b";")
        marker = int(marker_text)
        if marker > 255:  # the firmware marker is a uint8
            malformed += 1
            continue
        rows.append(Row(ms=int(ms_text), value=int(value_text), marker=marker))

    nominal_ok = all(row.ms == interval_ms * index for index, row in enumerate(rows))
    return ParsedCapture(rows=tuple(rows), malformed_count=malformed, nominal_ok=nominal_ok)


def build_payload(rows: list[Row]) -> bytes:
    """Inverse of `parse_payload` for valid rows (used by fakes, simulators and tests)."""
    return "".join(f"{r.ms};{r.value};{r.marker}\n" for r in rows).encode("ascii")
