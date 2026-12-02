"""Summarize raw validation captures: value resolution, step sizes, low-bit usage, timing.

Usage: python scripts/analyze_validation.py [data/validation]
Reads only the git-ignored validation directory; prints aggregate numbers, no addresses.
"""

from __future__ import annotations

import json
import sys
from collections import Counter
from math import gcd
from pathlib import Path

from intuition_lab.signal.payload import parse_payload


def main() -> int:
    folder = Path(sys.argv[1] if len(sys.argv) > 1 else "data/validation")
    files = sorted(folder.glob("*.raw"))
    if not files:
        print("no captures found")
        return 1
    all_values: list[int] = []
    step_counter: Counter[int] = Counter()
    print(f"{'file':<34} {'rows':>4} {'rate':>5} {'min':>5} {'max':>5} {'distinct':>8} {'qc'}")
    for raw in files:
        meta = json.loads(raw.with_suffix(".json").read_text(encoding="utf-8"))
        parsed = parse_payload(raw.read_bytes())
        values = [r.value for r in parsed.rows]
        all_values.extend(values)
        step_counter.update(abs(b - a) for a, b in zip(values, values[1:], strict=False))
        rate = meta["qc"]["metrics"]["effective_rate_hz"]
        print(
            f"{raw.name:<34} {len(values):>4} {rate:>5.1f} {min(values):>5} {max(values):>5} "
            f"{len(set(values)):>8} {meta['qc']['verdict']}"
        )
    distinct = sorted(set(all_values))
    diffs = [b - a for a, b in zip(distinct, distinct[1:], strict=False)]
    resolution = 0
    for d in diffs:
        resolution = gcd(resolution, d)
    low_bits = Counter(v & 0x1F for v in all_values)
    print()
    print(f"captures: {len(files)}, samples: {len(all_values)}, distinct values: {len(distinct)}")
    print(f"gcd of distinct-value spacing (effective quantization step): {resolution}")
    print(f"most common sample-to-sample steps: {step_counter.most_common(8)}")
    print(f"low 5 bits of values (value & 31): {dict(sorted(low_bits.items()))}")
    print(f"distinct values (first 40): {distinct[:40]}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
