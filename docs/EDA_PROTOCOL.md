# Working EDA protocol eda-p1 (provisional)

Machine-readable source: `backend/src/intuition_lab/protocol.py` (stored in the research database;
its SHA-256 enters every commitment). Lock it in AI Studio before the confirmatory series.
Order capture -> predict -> commit -> random outcome -> reveal is unchanged.

| Item | Value | Basis |
|---|---|---|
| Hand / placement | non-dominant hand, index + middle finger, medial phalanges, same every session | SPR recommendations [1] |
| Skin preparation | wash with water, no soap/alcohol; warm hands; room 20–25 °C (recorded) | [1], [2] |
| Stabilization | 10 min at session start, 3 min after a break; recorded, excluded from prediction and statistics | electrodes attached 5–10 min before recording [3] |
| Capture window | 10 s = 2 s baseline + 8 s analysis (500 samples, within the 600-sample buffer) | stable level/slope; SCR latency 1–3 s, rise 1–3 s [1] |
| Inter-trial interval | 30–45 s from the reveal, uniform, separate CSPRNG draw | half recovery 2–10 s, overlapping SCRs at short intervals [1], [4] |
| Reveal display | 5 s, then blank; optional blind mode (results after the block) | limits feedback-driven responses |
| Block | 25 trials, automatic, no input; long beep only at block end | sounds and movement evoke SCRs |
| Units | conductance nS = counts·10000/(3300−counts) (GSR Click: 3.3 V, 100 kΩ, 1 count = 1 mV); approximate, uncalibrated | board documentation [5] |
| QC 4-p | no contact (< 0.5 µS) fails; constant window and long flat run = warnings (a still subject can be constant for 10 s at the board's step size); motion: > 20 % of 0.2 s blocks change faster than 600 nS/s → void before commit | own data: still ≤ 16 %, moving ≥ 24 % (session 3) |
| Features v2 | baseline level, Δ level, slope, number of rises ≥ 100 nS, largest rise (0.2 s block means) | tonic/phasic split, simple method for short windows [1], [6] |
| Model | constant baseline until trained; L2 logistic regression, forward-chaining CV, integer artifact | design |
| Confirmatory | target 100 revealed, max 130 attempts, exact binomial two-sided, α 0.05; incomplete → descriptive only | requirements |

Separation of feedback and prediction: every capture starts at least 30 s after the previous
reveal; previous outcome and hit are stored as covariates.

Sources: [1] Boucsein et al. 2012, Psychophysiology 49:1017–1034, https://pubmed.ncbi.nlm.nih.gov/22680988 ·
[2] Boucsein, Electrodermal Activity, 2nd ed., Springer 2012 ·
[3] https://www.biopac.com/knowledge-base/eda-gsr-subject-preparation/ ·
[4] Bach et al. 2009, https://pmc.ncbi.nlm.nih.gov/articles/PMC2772899/ ·
[5] https://www.mikroe.com/gsr-click ·
[6] Greco et al. 2016 (cvxEDA), https://github.com/lciti/cvxEDA

## eda-p2 (current) — presentiment paradigm

Replaces eda-p1 after the owner's review: two neutral cards and a visible prediction mixed the
response to "hit/miss" with the response to the event, and neither card was arousing.

* One stimulus per trial, chosen by the CSPRNG after the prediction is committed: **RED** =
  emotional (sudden full-screen saturated red, harsh 0.45 s sound), **BLACK** = calm (dark neutral
  screen, silence); 2 s each. No flicker (photosensitivity).
* The prediction and hit/miss are hidden from the participant until the block ends.
* Post-stimulus GSR is recorded for 11 s as a manipulation check (`data/post-stimulus/`), never
  used for prediction. Research shows mean responses after RED vs BLACK and the pre-stimulus
  window per stimulus type (the classic presentiment comparison [7]).
* Expectation-bias control: the number of consecutive BLACK trials before each trial is reported
  with the pre-window change, because anticipation after runs of calm stimuli can mimic a
  pre-stimulus effect [8].
* Window, ITI, QC 4-p, features v2 and the model are unchanged.

[7] Mossbridge, Tressoldi, Utts 2012, https://pmc.ncbi.nlm.nih.gov/articles/PMC3478568/ ·
[8] Mossbridge et al. 2014, https://pmc.ncbi.nlm.nih.gov/articles/PMC3971164/ ·
colour and arousal: Wilms & Oberfeld 2018, https://pubmed.ncbi.nlm.nih.gov/28612080
