---
inclusion: always
---

# Scientific integrity rules (Intuition Lab)

Applies to every change. Requirement ids refer to `.kiro/specs/intuition-lab/requirements.md`.

1. **Order is mandatory:** capture -> predict -> commit -> generate -> reveal. The outcome is drawn only after the commitment is durably stored, immediately, with no deliberate delay (R2, R4).
2. **The predictor never touches outcomes.** `ai.inference`, `ai.features` and the recovery code must not import or call the random generator or read outcome tables. Boundaries are enforced by `tests/architecture` (R2.6, R4.7).
3. **Recovery never draws, redraws or substitutes an outcome.** Interrupted and void trials stay recorded and disclosed (R4).
4. **Never fabricate measurements or outcomes.** Simulated or fake-transport data always carry a non-`esp32` provenance and are never mixed with real data (R10).
5. **Frozen model and locked protocol:** no refitting or parameter change during the confirmatory phase; values marked provisional (P) are not final until locked in the preregistration.
6. **Raw payloads are stored verbatim before parsing or quality evaluation** (R9.5). Parsing and QC are pure functions of stored bytes and metadata.
7. **No floats in hashed records;** canonical JSON must be identical in Python and TypeScript (R20.5).
8. **Honest statistics:** exact binomial test only on the frozen model; incomplete campaigns are labelled; null results are reported as prominently as positive ones (R13).
9. Hardware results are reported as successful only if they ran against the real ESP32.
