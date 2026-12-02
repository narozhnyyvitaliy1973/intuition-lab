# Intuition Lab — research log

Running journal for the Kiroween 2026 report (deadline 2026-12-04). One participant (P-01),
one home-built GSR device (ESP32 + MIKROE-2860 GSR Click, 50 Hz), all data recorded locally.
Entries are appended in date order and never rewritten; corrections are new entries.

**Integrity.** Every prediction, ticket or ranking is written to an append-only, hash-chained
event log (`data/research.db`, table `events`) **before** the outcome exists. Protocols are
committed with their SHA-256 before the first session that uses them. Outcomes are entered after
the official draw and are chained as well. "Post-hoc" marks every finding that was found after
the outcome was known; such findings are hypotheses, not results.

**Working hypothesis (participant).** P-01 reports a lifelong "gut feeling" with an inverted
sign: worry before an event when it will turn out well, calm when it will turn out badly. The
project treats the gift as given and tries to isolate its physiological signature ("filter in a
radio receiver"), then tests the filter on outcomes nobody can know in advance.

## Protocol history

| Protocol | Committed (UTC) | Event | Hash (start) | Content |
|---|---|---|---|---|
| eda-p2 | 2026-11 (DB) | — | — | RED/BLACK presentiment trials, 10 s pre-window, CSPRNG outcome |
| lotto-p2 | 2026-11-11 18:10 | 178 | f1618188 | 6aus49 tickets A, B, C + **D** (strongest skin rise) |
| lotto-p3 | 2026-11-18 18:27 | 184 | bd3a6808 | + **F** (delayed rise after the ball), **G** (level holds) |
| lotto-p4 | 2026-11-18 18:49 | 186 | b620cdb2 | G dropped; + **H** (calm before + response after) |
| keno-p1 | 2026-11-18 19:41 | 188 | 9e7aa818 | KENO: rankings A, B, C, D, F, H of all 70 numbers; type k = first k |

Session format for lotteries: stabilization 3–10 min; each ball = 10 s "relax" screen, then the
ball rolls in and stays 10 s; numbers in CSPRNG order (6aus49: 49 numbers, then 10 Superzahl
digits; KENO: 70 numbers); one more 10 s pause after the last ball.

## Entries

### 2026-11-07…10 — device and stimulus checks
- Three-stage tract check (no contact / still / moving): device works.
- Stimulus test RED-BLACK-RED (fixed order, not an experiment): first RED gave +2.7 µS at 4–5 s,
  BLACK none, second RED +0.4 µS (habituation). The stimulus is effective; responses habituate.
- First training sitting, 10 RED/BLACK trials: almost no response to RED (level 5–6 µS);
  led to 4 RED variants and a responsiveness probe at the start of every sitting.
- Participant: the lab card task does not engage the gift ("what does it care whether a card is
  red or black"). Direction changed to real stakes: lottery.

### 2026-11-11 — Lotto 6aus49, draw 1 (participant alert)
- Committed 14:04 UTC (event 174), tickets A, B, C (defined in code; no separate protocol
  event yet). Result event 176.
- Drawn 11 20 21 23 31 49, Superzahl 8. Hits: A 0, B 1 (11), C 1 (20).
- 17 of 59 balls gave an explicit rise (≥ 0.05 µS), evenly over the session (no fatigue).
- Post-hoc: 3 drawn numbers (20, 11, 21) were in the top 8 of 49 by skin rise.

### 2026-11-14 — Lotto 6aus49, draw 2 (participant slept badly, fought sleep)
- Committed 14:41 UTC (event 179), tickets A, B, C, D. Result event 180.
- Drawn 11 15 17 32 39 49, Superzahl 3. Hits: A 0 + Superzahl, D 1 (32) + Superzahl, B 0, C 0.
- Only 1 explicit rise in the whole session — on Superzahl 3, which was drawn.
- Level 6.6 → 2.9 µS; drowsiness suppresses the signal.

### 2026-11-18 — Lotto 6aus49, draw 3
- Committed 15:11 UTC (event 181), tickets A, B, C, D. Result event 182.
- Drawn 7 8 10 12 13 42, Superzahl 3. Hits: A 2 (10, 12), D 2 (10, 12), C 1 (10), B 0.
- Ball 12 had the strongest rise of all 49 numbers and was drawn; 10 was 6th.
- Pre-registered ticket D over draws 2–3: 3 numbers of 12 (chance 1.47), p ≈ 0.16.

### 2026-11-18 — shape study of the 18 drawn numbers (post-hoc)
- 30 s window per ball (10 s before, 10 s ball, 10 s after), 11 features, 0.2 s resolution.
- Most consistent: more upward moves in the pause **after** the ball (percentile 0.66 / 0.58 /
  0.67, pooled 0.63, permutation p = 0.03, not significant after correction for 11 features).
- Mean curve: after a drawn ball the level holds about 4 s ("stump") while it keeps drifting
  down for the others.
- Complex "calm pause before + rise after": leave-one-draw-out percentile 0.64.
- Led to tickets F and H (pre-registered, events 184 and 186).

### 2026-11-19 — KENO, draw 1
- Committed 17:29 UTC (event 189), keno-p1, before the 18:50 cut-off. Result event 190.
- Drawn 8 9 16 17 18 19 28 30 33 36 45 47 48 51 53 54 55 58 63 64.
- Ticket played: H, type 3 (37 40 60): 0 of 3.
- Mean percentile of the drawn numbers per rule: H 0.50, F 0.52, A 0.49, B 0.53, C 0.46,
  **D 0.36** (drawn numbers responded *less*).
- 9 explicit rises, all on numbers that were not drawn; only 2 of 20 drawn numbers showed any
  rise (others: 22 of 50). Opposite to the 6aus49 draws (rise percentile 0.60 / 0.50 / 0.60).

### 2026-11-19 — consistency study over all 4 sessions (post-hoc)
- 14 features compared for drawn vs other numbers in each session.
- Same direction in all 4 sessions: level **holds** after the ball appears (0.54 / 0.53 / 0.51 /
  0.58), **upward moves after** the ball (0.66 / 0.58 / 0.67 / 0.53), **rise after** the ball
  (0.51 / 0.64 / 0.61 / 0.50). The size of the visible rise on the ball flips between games.
- KENO medians, drawn vs others: level held 7.9 s vs 3.8 s; ball-time activity 1.7 vs 2.8
  steps; net change over the ball 0 vs −0.8 steps.
- Leave-one-session-out with sign learning: held-out percentile 0.56 (0.57 / 0.57 / 0.59 / 0.50).

### 2026-11-19 — rule I pre-registered
- lotto-p5 (event 192, hash 4de1fb7f…) and keno-p2 (event 193, hash 9afcab17…), 19:27 UTC,
  before the KENO draw of 2026-11-20: I = percentile sum of "level holds after the ball",
  "upward moves after the ball", "rise after the ball".

### 2026-11-19 — all rules A…I on all 4 sessions (post-hoc review)
Tie-aware mean percentile of the drawn numbers (0.5 = chance), pooled over 38 drawn numbers,
permutation p (two-sided):

| Rule | 11.11 | 14.11 | 18.11 | KENO 19.11 | Pooled | p |
|---|---|---|---|---|---|---|
| A level change high | 0.52 | 0.57 | 0.62 | 0.47 | 0.52 | 0.71 |
| B level change low | 0.48 | 0.43 | 0.38 | 0.53 | 0.48 | 0.69 |
| D skin rise on ball | 0.60 | 0.50 | 0.59 | 0.37 | 0.46 | 0.29 |
| F rises after ball | 0.63 | 0.56 | 0.69 | 0.53 | 0.57 | 0.08 |
| H calm before + after | 0.60 | 0.66 | 0.75 | 0.50 | 0.58 | 0.06 |
| I stump + after | 0.61 | 0.63 | 0.63 | 0.56 | 0.59 | 0.03 |

- Two families. "On the ball" (A, B, D) changes sign between games and sessions: it behaves
  like a momentary orienting response that depends on state, not like a stable signal.
  "After the ball" (F, H, I; rank correlation 0.74–0.88 with each other) is above 0.5 in every
  session.
- A and B are mirror images (rank correlation −0.91): when one misses, the other hits.
- Why 6-number tickets miss even with a percentile around 0.6: the drawn numbers move up on
  average by ~5 places out of 49, which puts about one of them in a top 6.
- Several features and rules were compared, so p = 0.03 is not significant after correction.
  The test is the pre-registered rule I on future draws.
- Correction (pointed out by the participant): in KENO the top of rules A and D missed
  completely. A top-10: 0 of 20 drawn (chance of 10 random numbers missing all: 2.6 %);
  A or D top-10 together: 14 numbers, 0 drawn (chance 0.5 %). The strongest reactions *on the
  ball* marked numbers that were **not** drawn. In KENO types 9 and 10, 0 hits pays 2× the
  stake. In 6aus49 ticket A had 0, 0 and 2 hits (chance 0.73 per draw), so the pattern is not
  yet seen there. Hypothesis "strongest on-ball reaction = not drawn" (exclusion) is post-hoc.

### 2026-11-19 — primary hypotheses pre-registered (keno-h1)
- Event 196, 19:45 UTC, hash bc71f299…, before the KENO draw of 2026-11-20.
- H1 exclusion: fewer drawn numbers than chance among the first 10 of ranking A
  (null 2.857 per session; one-sided exact test). H2 inclusion: mean percentile of the drawn
  numbers under I above 0.5 (one-sided permutation test). α = 0.025 each.
- Sessions: every KENO session for the draws 2026-11-20 … 2026-12-03, as many as take place
  (the participant works; the number is not fixed in advance). 2026-11-19 is excluded.

### 2026-11-20 — KENO session for the draw of 2026-11-20
- Committed 15:51 UTC, keno-p2 (counts for H1/H2). 0 explicit rises in 70 balls. Result pending.

### 2026-11-20 — participant's idea: the feeling anticipates the NEXT ball (post-hoc)
- "I foresee the future; what matters is whether the next, still unknown number will win."
  Features at ball k were compared with the outcome of ball k+lag over the 4 sessions with
  results (permutation null keeps the time structure of the signal).
- Lag +1 (next ball): two features on the drawn side in all four sessions —
  calm skin while ball k is on screen (0.68 / 0.62 / 0.54 / 0.56, pooled 0.59, p = 0.05) and
  the level not falling in the pause before ball k (0.57 / 0.64 / 0.70 / 0.58, pooled 0.61,
  p = 0.01). That is 10–30 s before the winning ball appears.
- The pause directly before the winner (= "after" pause of ball k) shows nothing at lag +1;
  its effect is at lag 0 (after the winner, 0.58).
- 8 features × 4 lags = 32 comparisons: a minimum p of 0.01 is expected by chance about one time
  in four. Consistency over all four sessions is the stronger argument.

### 2026-11-20 — rule J committed before the draw
- Retro check on the 4 finished sessions (in-sample, J was found on them): mean percentile of
  the drawn numbers 0.68 / 0.68 / 0.66 / 0.61; the J top-ranked number was drawn in 3 of 4
  sessions; 6aus49 ticket J on 2026-11-14 had 2 numbers + Superzahl.
- lotto-p6 (event 199, hash 2ed30db7…), keno-p3 (event 200, hash 9ce3d9ce…), 16:07 UTC.
- J ranking of today's KENO session committed as an addendum (event 201, 16:07 UTC), computed
  from the raw captures already sealed at 15:51 UTC; the draw is at 18:10 UTC.
  Type 3: 61 29 55; type 10: 61 29 55 65 64 27 57 23 60 67.
- J is not part of the pre-registered H1/H2; it is tested separately from this draw on.

### 2026-11-20 — KENO draw 2 (first out-of-sample test of I, J and the exclusion idea)
- Result event 202. Drawn 7 11 13 20 26 28 34 37 42 47 49 50 56 60 62 63 66 67 68 69.
- Mean percentile of the drawn numbers: J 0.44, I 0.48, H 0.46, F 0.49, A 0.52, B 0.48,
  C 0.48, D 0.66. Session had 0 explicit rises in 70 balls (weak signal day).
- J type 3 (61 29 55): 0 of 3. A top 10: 5 drawn (chance 2.86) — opposite of 2026-11-19.
- H1 so far (1 session): 5 vs 2.86 expected, against H1. H2 so far: 0.48, at chance.
- The rules that looked best on past data fell to chance on the first new draw, and the rule
  that looked worst (D) looked best. This is what regression to the mean looks like when
  rules are selected on few sessions. Proposal: no new rules until the end of the test period.

### 2026-11-27 — KENO draw 3 (second session of the test period)
- Committed 17:27 UTC (keno-p3, all rules incl. J), 7 explicit rises. Ticket could not be
  bought (LUGAS monthly deposit limit reached; stake was intended during the session).
- Drawn (official, Lotto Bayern) 4 17 19 21 26 27 28 30 34 37 39 43 44 48 56 58 59 62 65 67;
  result event 204. The participant first sent last week's numbers by mistake; caught before
  recording.
- Type 10 per rule: A 5 (2 €), D 4, F 4, I 4, J 3, B 3, H 2, C 1 (chance 2.86).
  A also: type 5 = 4 of 5 (7 €), type 4 = 3 of 4 (2 €), type 3 = 2 of 3 (1 €).
- Mean percentile: D 0.55, J 0.51, A 0.51, B 0.50, F 0.48, C 0.46, I 0.45, H 0.42.
- A type 10 has now won in all three KENO draws (0, 5, 5 hits). Chance per draw 13.5 %;
  only 27.11 is out-of-sample for this observation (proposed 20.11, not committed).
- Pre-registered tests after 2 of the test sessions: H1 (fewer drawn in A top 10) 10 vs 5.71
  expected — the opposite direction; H2 (I percentile) 0.48 and 0.45 — at or below chance.

### 2026-11-28 — deep check of rule A (post-hoc)
- All 3 KENO sessions together: A top 10 held 0 + 5 + 5 = 10 drawn numbers vs 8.57 expected,
  P(≥ 10) = 0.34. Counting only from 20.11 gives P = 0.025, but that start point was chosen
  after seeing 19.11.
- Mean percentile of all drawn numbers under A: 0.47 / 0.51 / 0.51 — the drawn numbers as a
  whole are not ranked higher; the hits sit in the top, the rest of the drawn numbers are spread
  down to the bottom.
- Small changes of A's time windows give KENO top-10 totals of 8–11 (chance 8.57): no stable
  effect.
- A score correlates with the position in the session (+0.17 … +0.51): later balls tend to get
  higher A because the downward drift flattens. A partly measures "when", not "which".
- 20.11: A scores of the top 10 are below one recording step (≤ 0.024 µS, several exact ties at
  0.000 broken by CSPRNG). 27.11: real rises (59 +0.12, 58 +0.09, 65, 62); 4 of the top 5 drawn
  (chance 2 %), but of the ~7 explicit rises of that session about 2 were drawn (chance ~2).
- A top-10 drawn vs not drawn: same average curve shape — no distinguishing feature found.
- Conclusion: consistent with chance so far; keep the rules fixed and finish the test period.

### 2026-11-29 — ball atlas: every drawn ball (78) of 6 draws (post-hoc)
- Private file `data/lotto/ball-atlas.md` + SVG small multiples per session: 30 s curve per
  drawn ball (10 s before, ball, 10 s after) at 0.5 s, pattern class, ranks under A D F H I J.
- 6aus49 (18 drawn vs 129 others): flat pause before the ball 56 % vs 30 % (p = 0.03);
  late rise after the ball 56 % vs 37 % (p = 0.11); rise on the ball 28 % vs 17 %.
- KENO (60 drawn vs 150 others): no pattern differs — rise on ball 12 % vs 12 %, late rise
  33 % vs 32 %, flat pause before 40 % vs 45 %.
- Timing of on-ball rises is the same for drawn and others (median peak 3.2 s vs 3.0 s).
- Largest single reactions on drawn balls: 59 (+6.4 steps, 27.11), 58 (+4.5), 12 (+3.7, 18.11),
  32 (+3.5, rising until the end of the ball, 14.11), 65 (+2.9), 20 (+2.5), 21 (+2.3 at 5 s).
  Comparable reactions also occurred on numbers that were not drawn.
- The after-ball and calm-before rules (F, H, I, J) were built on the three 6aus49 draws; on
  the KENO draws they are at chance. Open question: does the effect depend on the game/stake
  (6aus49 jackpot vs KENO) or were the rules fitted to the 6aus49 data? The 6aus49 draw of
  2026-12-02 is the next out-of-sample test (rules committed in lotto-p6).

### 2026-12-01 — KENO session for the draw of 2026-12-01
- Committed 17:03 UTC (event 206, keno-p3, all rules A–J), before the 17:50 UTC cut-off.
  0 explicit rises in 70 balls (weak signal day). Result pending.

### 2026-12-01 — KENO draw 4 (third session of the test period; 4 tickets bought)
- Drawn (official, Lotto Bayern) 1 7 10 13 21 23 25 27 36 38 40 43 44 46 49 50 53 58 61 64;
  result event 207. Session had 0 explicit rises.
- **F (rises after the ball), committed in keno-p1 since 19.11:** type 3 = 3 of 3 (16 €,
  chance 2.1 %), type 6 = 5 of 6 (15 €), type 5 = 4 of 5 (7 €), type 10 = 6 of 10 (5 €);
  top 10: 38 7 27 1 10 13. H type 2 = 2 of 2 (6 €).
- Mean percentile: C 0.60, F 0.57, I 0.56, H 0.55, D 0.53, A 0.53, B 0.51, J 0.49.
- A type 10: 3 of 10, no win (first loss after three wins).
- Pre-registered after 3 test sessions: H1 A top 10 = 5 + 5 + 3 = 13 vs 8.57 (opposite
  direction); H2 I percentile 0.48 / 0.45 / 0.56, mean 0.50.
- Eight rules are compared per draw, so one rule reaching ~2 % is expected now and then;
  F's KENO record so far (19.11–1.12): 0.53 / 0.49 / 0.48 / 0.57.

### 2026-12-02 — exact probability recount, KENO 19.11–01.12 (4 draws)
- Top-10 hits per rule (chance 11.43 over 4 draws): F 15 (P≥ 0.13), A 13 (0.34), D 13 (0.34),
  B 11, C 11, H 10; I and J (from 20.11, 3 draws, chance 8.57): 10 and 8.
- Mean percentile of the drawn numbers, all rules 0.48–0.53, permutation p 0.32–0.88.
- Money, 1 € per ticket per draw: best F type 3 +12 €, F type 6 +11 €; the best of 6 rules ×
  9 types reaches +12 € by chance in 45 % of simulated random rankings.
- Single events: A type 10 three wins in a row 1 in 402; ≥ 5 of top 10 in two given draws
  1 in 83; F type 3 = 3 of 3 1 in 48. With 8 rules watched per draw, some rule shows a
  1-in-48 event in about half of all 4-draw periods.
- Pre-registered: H1 not supported (A top 10 = 13 vs 8.57; the opposite direction has
  P = 0.047). H2 not supported (I percentile 0.497, P = 0.54).

### 2026-12-02 — submitted to Kiroween 2026
- Devpost project "Intuition Lab", category Frankenstein; repository
  github.com/narozhnyyvitaliy1973/intuition-lab; demo video https://youtu.be/m56ShpU1m6s
  (2:53, synthesized narration). Editable until 2026-12-04 14:00 PT; no changes to the
  repository after the deadline.

### 2026-12-01 — KENO stage change (from the next session on)
- At the participant's request the KENO stage uses his own picture (`data/keno-background.jpg`)
  with 2 × 10 result cells. While a ball is shown, its number appears in the cells where it
  would land if drawn (sorted order), with brightness proportional to
  C(n−1, k−1)·C(70−n, 20−k), relative to the most likely cell.
- Analysis rules are unchanged. The stimulus changes: low and high numbers now show one or two
  cells, middle numbers seven to nine. Sessions before and after the change are reported
  separately as well as together.

## Open questions
- Does the direction of the visible rise depend on the game, the participant's state or chance?
- Is the consistent signature ("stump, then a delayed response") real or a product of searching
  many features? Only pre-registered rules on future draws can answer this.
- Effect of sleep/drowsiness: needs a pre-session state rating.
