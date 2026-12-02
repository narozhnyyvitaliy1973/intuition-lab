# Hardware validation — ESP32 GSR instrument

Status: task 2.3 done, task 2.4 in progress. Firmware, SPI parameters and Wi-Fi unchanged.
QC rules are **provisional** (`qc_version 2-p`); no final scientific thresholds are fixed here.

Raw data (git-ignored, never modified after capture):
* `data/validation/` — session 1 (1 self-test + 10 × 6 s captures, 2026-11-08 11:38–11:40 UTC)
* `data/validation-session2/` — session 2 (2 × 3 s captures, 12:09 UTC)
* `data/validation-reprocessed/` — re-processing outputs (`reprocess_qc_2-p.json`, `bit_analysis.json`)

Tools: `il device reprocess`, `il device analyze`, `il device reaction` (see README).

## Session 1 — connectivity and acquisition

W540 and ESP32 on the same Wi-Fi network; ICMP ping 7–37 ms; TCP port 12345 reachable. Whether
electrodes were attached to a person was not recorded; values must not be interpreted
physiologically.

| Check | Result |
|---|---|
| Downloads | 11/11 |
| Rows per 6 s capture (S→E ≈ 6.5 s) | 317–333 (9 of 10 within 317–322) |
| Effective rate | 48.8–51.1 Hz (median ≈ 49.4 Hz; self-test 1 s: 47.5 Hz) |
| Nominal timing (`ms = 20·i`) / malformed lines | ok / 0 in all captures |
| Nonce fraction in window | 1.000 in all captures; all payload hashes distinct |
| Value range | 2559–3119 ADC counts, slow downward drift over ≈ 2.5 min |

### Re-processing with QC 2-p (originals unchanged, file hashes verified before/after)

Rule change (provisional): only a completely constant window fails (`constant_window`); a long
unchanged run produces the warning `low_variability`, which does not void a capture.

| QC version | PASS | FAIL | Warnings |
|---|---|---|---|
| 1 (flat run > 100 samples = fail) | 3 / 11 | 8 (`flat_run`) | — |
| 2-p | 11 / 11 | 0 | 8 × `low_variability` |

### 12-bit distribution and steps (3 294 samples, 11 captures)

Measured:
* 36 distinct values out of 4 096 possible codes.
* Fraction of samples with bit k set (LSB first): b0 1.00, b1 1.00, b2 1.00, b3 0.94, b4 0.80, b5 0.66, b6 0.34, b7 0.24, b8 0.66, b9 0.91, b10 0.01, b11 1.00.
* Bits b0–b2 were 1 in every sample. In a 12-bit signal with noise these bits are expected near 50 %.
* Only 4 of 32 low-five-bit patterns occur (`11111` 2 429, `01111` 654, `10111` 207, `11011` 4).
* 97 % of consecutive-sample steps are 0; the gcd of the nonzero steps and of the spacing between distinct values is 4.

Not established (hypotheses that need further evidence):
* The data show that the **transmitted values** use few distinct codes and that the three lowest bits are constant. They do **not** show what the ADC's effective resolution is. Possible explanations include the ADC itself, a digital read-out effect (SPI clock rate relative to the supply voltage, bit alignment, data-line idle level) or the analog front end. The ADC part and circuit are undocumented.
* Long constant runs may be explained by a slowly varying input combined with coarse steps; this needs a test with a known varying input (or an oscilloscope on the SPI lines).

## Session 2 — saturation

Two 3 s captures (and the opt-in hardware pytest) returned **4095 in every sample** (full scale).
Transport, timing, nonce and row counts were normal. QC 2-p correctly fails these captures
(`constant_window`, `saturation_run`).

Measured: the ADC value is pinned at the maximum code. Hypotheses (not established): electrodes
detached or open circuit (if the front end measures resistance, an open input drives the reading
to full scale), or the data line reading all ones. Re-check with electrodes attached.

## Sensor reaction check (prepared, not yet run with a person)

`il device reaction` records 11 segments of 10 s (≈ 2 min total, ≈ 1 s download gap between
segments): rest 3 × 10 s → **deep breath** (audible double beep 2 s into the segment) → recovery
3 × 10 s → deep breath → recovery 3 × 10 s. Start and end are marked by three short beeps.
Outputs per run in `data/validation/reaction-<utc>/`: verbatim `seg*.raw` + `.json`,
`session.json` (plan, cue times, QC, descriptive analysis) and `plot.svg` (phase bands, cue
markers, gaps). The analysis reports, per cue, the baseline (median of the 2 s before the cue),
the largest deviation 0.5–8 s after the cue, its latency and its ratio to the rest-phase range,
in ADC counts with unknown sign convention. It is labelled "not an experiment".

Dry run with the fake transport: completed, 11 segments, plot written (simulated data, no
physiological meaning).

## Session 3 — three-stage functional check of the measurement chain (2026-11-08)

Data: `data/validation/tract-20261108/` (per stage: verbatim `cap*.raw` + `.json`, `plot.svg`,
`stage_summary.json`; settling periods recorded separately in `settle/` and excluded from the
statistics; `comparison.svg` and `report.json` for the session). Each stage = 3 consecutive
10 s captures; the ≈ 0.47–0.50 s download gaps between captures are marked in all plots.
Before each stage the user confirmed in chat; because typing moves the hand, a settling period
(10 s for stage 1, 60 s for stages 2 and 3) was recorded first.

| Stage | n | min | max | mean | sd | repeated neighbours | at 4095 |
|---|---|---|---|---|---|---|---|
| 1 Electrodes off | 1500 | 0 | 7 | 2.1 | 2.2 | 94 % | 0 % |
| 2 On, fingers still | 1500 | 1767 | 1823 | 1787.0 | 11.8 | 97 % | 0 % |
| 3 On, fingers moving | 1500 | 1655 | 2047 | 1849.7 | 131.3 | 87 % | 0 % |

Transport (all 9 captures): 521–522 rows, 49.5–49.7 Hz, nonce fraction 1.000, no malformed
lines, nominal sample numbering, no stale buffer (hash chain across stages), payload hashes
verified.

Findings:
* Electrodes off vs on: clearly different (mean ≈ 2 vs ≈ 1787 counts).
* Fingers still: stable within ± 30 counts; a slow drift of ≈ 50 counts over 30 s (≈ 3 % of the
  level), consistent with the end of a settling transient.
* Fingers moving: range 392 counts vs 56 when still (sd 131 vs 12); the device registers
  movement clearly.
* No transmission errors, gaps, wrong markers or reused buffers.

Observations (not faults): with electrodes off the reading sits near 0, not at 4095. The
full-scale 4095 readings of session 2 were taken in an undocumented electrode state and are not
explained by this session. Equal neighbouring values are frequent in every stage.

**Conclusion: the device works** (measurement chain functional; it distinguishes electrode
contact and registers movement).

Implications for the experiment protocol (to be decided by the owner, nothing changed):
movement causes large changes followed by a recovery of tens of seconds (owner observation,
consistent with stage 3). The provisional ITI of 10 s is therefore likely too short, and the
participant should not type or press keys during trials. The recorded settling periods can be
used to estimate the recovery time.

## Open items before the protocol lock
1. Run the reaction check with electrodes attached (owner present).
2. ≥ 20 further 6 s captures with electrodes attached.
3. Decide (owner) the provisional QC rules for the preregistration; current proposal is QC 2-p.
4. Optional: inspect the SPI lines or obtain the circuit/ADC details to explain the bit pattern.
