"""IL-CJSON v1: canonical JSON for hashing (design section 3.1).

Hand-written on purpose: `json.dumps` differs from the specification (DEL, U+2028, lowercase
hex escapes, key ordering by UTF-16 code units). The TypeScript implementation follows the same
rules and both are checked against `tests/golden/canonical_v1.json`.

Rules: objects, arrays, strings, integers in [-(2^53-1), 2^53-1], booleans, null. No floats.
Keys are printable ASCII (0x20-0x7E), sorted by UTF-16 code units, unique. Output is pure ASCII:
`"` and `\\` escaped, \\b \\t \\n \\f \\r short escapes, every other code unit < 0x20 or >= 0x7F
as `\\u` + 4 lowercase hex digits (astral characters as surrogate pairs). No whitespace.
"""

from __future__ import annotations

import hashlib
import json
from typing import Any

MAX_SAFE_INT = 2**53 - 1
_SHORT = {0x22: '\\"', 0x5C: "\\\\", 0x08: "\\b", 0x09: "\\t", 0x0A: "\\n", 0x0C: "\\f",
          0x0D: "\\r"}


class CanonicalError(ValueError):
    """The value cannot be represented in IL-CJSON v1, or a text is not canonical."""


def _utf16_units(text: str) -> list[int]:
    for ch in text:
        if 0xD800 <= ord(ch) <= 0xDFFF:
            raise CanonicalError("lone surrogate in string")
    data = text.encode("utf-16-be")
    return [(data[i] << 8) | data[i + 1] for i in range(0, len(data), 2)]


def _string(text: str) -> str:
    out = ['"']
    for unit in _utf16_units(text):
        short = _SHORT.get(unit)
        if short is not None:
            out.append(short)
        elif unit < 0x20 or unit >= 0x7F:
            out.append(f"\\u{unit:04x}")
        else:
            out.append(chr(unit))
    out.append('"')
    return "".join(out)


def _key_ok(key: object) -> str:
    if not isinstance(key, str):
        raise CanonicalError("object keys must be strings")
    if not all(0x20 <= ord(ch) <= 0x7E for ch in key):
        raise CanonicalError("object keys must be printable ASCII")
    return key


def _encode(value: Any, out: list[str]) -> None:
    if value is None:
        out.append("null")
    elif value is True:
        out.append("true")
    elif value is False:
        out.append("false")
    elif isinstance(value, int):
        if not -MAX_SAFE_INT <= value <= MAX_SAFE_INT:
            raise CanonicalError("integer outside the safe range; use a decimal string")
        out.append(str(value))
    elif isinstance(value, float):
        raise CanonicalError("floats are not allowed in hashed records")
    elif isinstance(value, str):
        out.append(_string(value))
    elif isinstance(value, list | tuple):
        out.append("[")
        for index, item in enumerate(value):
            if index:
                out.append(",")
            _encode(item, out)
        out.append("]")
    elif isinstance(value, dict):
        keys = sorted((_key_ok(k) for k in value), key=lambda k: [ord(c) for c in k])
        out.append("{")
        for index, key in enumerate(keys):
            if index:
                out.append(",")
            out.append(_string(key))
            out.append(":")
            _encode(value[key], out)
        out.append("}")
    else:
        raise CanonicalError(f"unsupported type {type(value).__name__}")


def canonical(value: Any) -> str:
    """Canonical text (pure ASCII)."""
    out: list[str] = []
    _encode(value, out)
    return "".join(out)


def canonical_bytes(value: Any) -> bytes:
    return canonical(value).encode("ascii")


def H(value: Any) -> str:  # short name used throughout the design
    """Lowercase hex SHA-256 of the canonical encoding."""
    return hashlib.sha256(canonical_bytes(value)).hexdigest()


def _reject_float(text: str) -> Any:
    raise CanonicalError("floats are not allowed")


def _no_duplicates(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise CanonicalError("duplicate key")
        result[key] = value
    return result


def parse(text: str) -> Any:
    """Parse JSON text strictly (no floats, no duplicate keys, no NaN/Infinity)."""
    try:
        return json.loads(
            text,
            parse_float=_reject_float,
            parse_constant=_reject_float,
            object_pairs_hook=_no_duplicates,
        )
    except json.JSONDecodeError as exc:
        raise CanonicalError(f"invalid JSON: {exc.msg}") from exc


def is_canonical(text: str) -> bool:
    """True if `text` is exactly the canonical encoding of the value it denotes."""
    try:
        return canonical(parse(text)) == text
    except CanonicalError:
        return False
