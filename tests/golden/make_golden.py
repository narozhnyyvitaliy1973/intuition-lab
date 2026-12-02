"""Generate the shared golden vectors from the Python reference implementation.

Run: backend\\.venv\\Scripts\\python.exe tests\\golden\\make_golden.py
The output files are consumed by pytest and (later) Vitest; changes require review.
"""

from __future__ import annotations

import json
from pathlib import Path

from intuition_lab.core.canonical import H, canonical, is_canonical, parse

HERE = Path(__file__).resolve().parent

VALID = [
    ("empty_object", "{}"),
    ("empty_array", "[]"),
    ("null", "null"),
    ("booleans", "[true,false]"),
    ("nested_key_order", '{"b":{"z":1,"a":[3,2,1]},"a":0,"B":2,"_":3, " ":4}'),
    ("quote_backslash_slash", '"a\\"b\\\\c/d"'),
    ("short_escapes", '"\\b\\t\\n\\f\\r"'),
    ("all_c0_controls", json.dumps("".join(chr(c) for c in range(0x20)))),
    ("del", '"\\u007f"'),
    ("latin1_and_e_acute", '"\\u0080\\u00e9"'),
    ("line_separator", '"\\u2028\\u2029"'),
    ("bmp_max", '"\\uffff"'),
    ("astral_emoji", '"\\ud83d\\ude00"'),
    ("mixed_scripts", '"Gr\\u00fc\\u00dfe \\u041f\\u0440\\u0438\\u0432\\u0435\\u0442 \\u65e5"'),
    ("safe_integers", "[-9007199254740991,0,9007199254740991,-1]"),
    ("printable_ascii", json.dumps("".join(chr(c) for c in range(0x20, 0x7F)))),
    ("key_with_symbols", '{"a-b":1,"a b":2,"a_b":3,"A":4}'),
]

INVALID_TEXTS = [
    ("negative_zero", "-0"),
    ("float", "1.0"),
    ("exponent", "1e3"),
    ("too_large_integer", "9007199254740992"),
    ("lone_surrogate", '"\\ud800"'),
    ("non_ascii_key", '{"\\u00e9":1}'),
    ("duplicate_key", '{"a":1,"a":2}'),
    ("whitespace", '{"a": 1}'),
    ("unsorted_keys", '{"b":1,"a":2}'),
    ("uppercase_hex_escape", '"\\u00E9"'),
    ("raw_non_ascii", '"\u00e9"'),
    ("escaped_slash", '"\\/"'),
    ("leading_plus_space", " 1"),
]


def main() -> None:
    valid = []
    for name, text in VALID:
        value = parse(text)
        text_canonical = canonical(value)
        valid.append(
            {"name": name, "value_json": text, "canonical": text_canonical, "sha256": H(value)}
        )
    invalid = []
    for name, text in INVALID_TEXTS:
        assert not is_canonical(text), name
        invalid.append({"name": name, "text": text})
    doc = {
        "spec": "IL-CJSON v1",
        "note": "valid: canonical(parse(value_json)) == canonical and sha256 matches; "
        "invalid: is_canonical(text) must be false",
        "valid": valid,
        "invalid": invalid,
    }
    (HERE / "canonical_v1.json").write_text(
        json.dumps(doc, indent=2, ensure_ascii=True) + "\n", encoding="ascii"
    )
    print(f"wrote {len(valid)} valid and {len(invalid)} invalid vectors")


if __name__ == "__main__":
    main()
