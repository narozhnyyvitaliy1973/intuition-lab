# Requirements Document — Intuition Lab

**Status:** DRAFT v0.3 — aligned with `docs/ARCHITECTURE_PROPOSAL.md` v0.3; awaiting human review. No design, tasks, code, tests or dependencies exist yet.
**Project root:** `C:\f\proj\kiro\hak` (future Git repository root; `.kiro/` lives here and must remain tracked).
**Deadline:** Kiroween 2026 submission closes **Dec 4, 2026, 2:00 pm PT (22:00 UTC)**; judging period **Dec 16, 2026 – Jan 29, 2027**, per the [official rules](https://kiroween.devpost.com/rules) (read 2026-11-07; re-verify before submission).
**Language policy:** specs and documentation in English; team communication in Russian.

## Revision notes (v0.2 → v0.3)

- The product is now explicitly **two environments**: the **Local Laboratory** (`lab`, real experiments) and the **Public Showcase** (`showcase`, static, read-only, historical playback). Public visitor experiment execution is removed.
- The Showcase is a **static site** (no Python at runtime). FastAPI exists only in the Lab.
- **No artificial delay** between commitment and outcome generation; latency is recorded.
- **Crash recovery rewritten:** recovery never draws, redraws or substitutes an outcome; interrupted trials stay recorded and disclosed; the policy is locked before confirmatory data collection.
- **Evidence claims restated** (five categories); no claim that a local hash chain or Git history independently proves a physical experiment.
- Added: roles/capabilities, publication workflow (Approved Research Export), historical playback, Proof Panel, independent technical verification workflow, competition compliance, deployment/CI/release/rollback/availability, early real experiment and exploratory reporting at any N.
- Simplified: removed hold parameter, visitor receipts, writable public demo DB; Halloween theme removed (professional scientific design).

---

## Introduction

Intuition Lab is a **hypothesis-testing platform**, not a demonstration that precognition exists. It asks one narrow question:

> Do galvanic skin response (GSR/EDA) signals recorded *before* an independently generated random binary event (RED / BLACK) carry statistically detectable information about that event?

Under the null hypothesis (H0) the expected hit rate is 50%, and H0 is the expected result. If (a) the outcome comes from an unbiased generator independent of everything the predictor sees, and (b) each prediction is durably committed before the outcome exists, then under H0 the hit rate is 50% for *any* predictor. Validity therefore rests on **ordering, independence and a frozen analysis plan**, not on model quality.

**Judges and the public cannot conduct physiological experiments** (they lack the ESP32 instrument). The public application therefore presents **recorded, authentic, historical experiments** with integrity checks and honest statistics, and never pretends to generate new experiments. Developers and judges can independently run **technical verification** locally using simulated data, which is explicitly distinguished from a physiological experiment.

### Decisions applied (owner-approved)

| # | Decision |
|---|---|
| 1 | Project root `C:\f\proj\kiro\hak`; `.kiro` inside it. ESP32 firmware stays unchanged. |
| 2 | Exploratory training phase → frozen model → independent confirmatory phase; fixed N; two-sided exact binomial test, α = 0.05. |
| 3 | Provisional targets: 100 training + 100 confirmatory trials (**insufficient to establish small effects with useful power**); window 6 s (2 s baseline + 4 s analysis); minimum ITI 10 s. Provisional until hardware validation. |
| 4 | Modular monolith; Vue 3 + TypeScript; Python + FastAPI (Lab only); SQLite with raw-window BLOBs; frozen, versioned ML models as JSON artifacts. |
| 5 | Roles `lab` and `showcase`; real experiments only in the Lab; Showcase = authentic historical playback; read-only approved datasets. |
| 6 | Separate deployment on the existing Hetzner VPS, isolated from Museum Puzzles. |
| 7 | MIT license; professional scientific visual design (not Halloween-themed); no mandatory MCP. |
| 8 | Public repository; `_reference`, credentials, private data and unapproved artifacts are excluded. |
| 9 | Immediate outcome generation after durable commit (no deliberate delay). |

### Priority legend

| Tag | Meaning |
|---|---|
| **MVP-Must** | Required for a credible, honest submission. |
| **MVP-Should** | Desired; cut first if schedule slips, without invalidating the science or the rules compliance. |
| **Post-MVP** | Not planned before Dec 4. |

### Integrity scope and evidence claims

**A. Experimental ordering integrity (MVP-Must).** Protects against software bugs, operator mistakes, hindsight bias and accidental leakage in good-faith operation: state machine, database ordering constraints, outcome confidentiality until `REVEALED`, durable commit-before-draw, frozen model, locked protocol, automated tests.

**B. Evidence presented to viewers.** The platform shows what its **recorded execution sequence** says. The Proof Panel (R23) separates five categories: (1) consistency of recorded events; (2) detection of modifications; (3) reproducibility of prediction and statistics; (4) independent evidence, where available; (5) limitations of evidence controlled entirely by the operator.

**C. Not claimed.** The platform SHALL NOT claim that a local hash chain, a Git history, or any bundle independently proves that a physical experiment happened exactly as recorded, nor that it protects against a malicious operator who controls hardware, software, database and publication.

### Glossary

- **Trial** — capture → predict → commit → draw → reveal.
- **Capture window** — 6 s of GSR (provisional): first 2 s baseline, last 4 s analysis.
- **Commitment** — durable record of the prediction and its input/model hashes, written before the outcome exists.
- **REG** — Random Event Generator; the only producer of outcomes.
- **Phase** — `training`, `confirmatory`, `validation`, `demo`. **Provenance** — `esp32` or `simulated`.
- **Frozen model** — hashed JSON model artifact recorded before the first confirmatory trial.
- **Interrupted trial** — a trial that ended without a durable outcome after commitment (`INTERRUPTED_POST_COMMIT`).
- **Approved Research Export (bundle)** — immutable, allow-listed, pseudonymized dataset package approved for publication.
- **Playback** — read-only re-presentation of recorded data; never generates new random events.
- **Run id** — random id generated at each Lab process start.

---

## Part I — Scientific core (Local Laboratory)

### Requirement 1 — Roles and capabilities
**Priority:** MVP-Must

**User Story:** As a project owner, I want two clearly separated environments so that real experiments stay private and the public site can only show approved evidence.

#### Acceptance Criteria
1. THE system SHALL provide two roles: `lab` (FastAPI backend + Lab SPA build, local) and `showcase` (static SPA build + published data; **no server-side application code at runtime**).
2. THE capabilities SHALL be:

| Capability | `lab` | `showcase` |
|---|---|---|
| Device connection/control | yes | no |
| Run trials / generate outcomes | yes | **no** |
| Train / freeze models | yes | **no** |
| Export wizard / publish-check | yes | no |
| Historical playback | yes (local sessions) | yes (published bundles) |
| Read-only views of data, models, statistics | yes | yes |
| Download approved bundles | n/a | yes |

3. THE Showcase artifact (built `dist/` and container image file tree) SHALL contain no code for device access, trial execution, outcome generation, model training, or export; an automated scan SHALL fail the build otherwise.
4. THE Showcase SHALL make no network requests other than same-origin `GET` requests for its own assets and static files under `/data/`; the Content-Security-Policy SHALL enforce `connect-src 'self'`; an automated test SHALL verify that non-`GET`/`HEAD` methods receive HTTP 405.
5. THE Lab SHALL bind to `127.0.0.1` by default; binding to another interface SHALL require an explicit option and print a warning.
6. THE Lab SHALL refuse to open a database whose `meta.db_kind` is not `research`.
7. THE Lab SHALL expose a capabilities endpoint; the UI SHALL render only controls the backend advertises.

### Requirement 2 — Strict trial ordering
**Priority:** MVP-Must

**User Story:** As a researcher, I want it structurally impossible to produce or use an outcome before the prediction is committed.

#### Acceptance Criteria
1. THE system SHALL model each trial as a state machine: `CREATED → CAPTURING → CAPTURED → PREDICTED → COMMITTED → OUTCOME_GENERATED → REVEALED`, with terminal failure states `VOID_PRE_COMMIT` (reachable only before `COMMITTED`) and `INTERRUPTED_POST_COMMIT` (reachable only from `COMMITTED`).
2. `OUTCOME_GENERATED` SHALL be entered only after the outcome row is durably stored.
3. WHEN a transition is requested out of order THEN the system SHALL reject it, leave the state unchanged and log the attempt.
4. THE REG SHALL be invoked for a trial only after the commitment row is durably stored.
5. THE database SHALL reject (constraint or trigger) an outcome row for a trial without a commitment row of smaller sequence number, and SHALL allow at most one outcome per trial.
6. THE Predictor module SHALL have no import-time or run-time access to the outcome table or the REG. This SHALL be verified by a static import-boundary test and a runtime test in which any outcome access during prediction fails.
7. THE REG SHALL receive no prediction, window or model content.
8. FOR every revealed trial the stored event sequence numbers SHALL satisfy `capture_completed < prediction < commitment < outcome < reveal` (property-based test over randomized schedules and injected failures).
9. EACH state change SHALL be persisted in a single database transaction together with its event, hash-chain link and records, so a failure leaves either the previous or the new state, never a mixture; the state `CAPTURING` SHALL be durably recorded **before** the device is contacted; event sequence numbers SHALL be gapless.

### Requirement 3 — Outcome confidentiality in live trials
**Priority:** MVP-Must

**User Story:** As a researcher, I want live-trial outcomes unobtainable through any application interface before formal reveal.

#### Acceptance Criteria
1. THE Lab API and every endpoint, SSE stream, export and log SHALL NOT return, stream or log the outcome of a trial not in state `REVEALED`.
2. Response schemas for non-revealed trials SHALL not contain an outcome field at all (not null, not masked).
3. THE reveal SHALL be one database transaction that sets `REVEALED`, stores the reveal sequence number and hit/miss, and then returns the outcome; it SHALL be idempotent for already revealed trials.
4. Hit/miss SHALL be computed once by the backend and stored; the frontend SHALL NOT compute it.
5. Statistics and exports SHALL include only `REVEALED` trials.
6. An automated API test SHALL iterate every trial state × every route/stream and assert that no outcome value appears in any body, header or log line.
7. THIS requirement concerns application interfaces of live trials in the Lab. Direct reads of the SQLite file are out of scope (Integrity scope C).
8. In the Showcase all published trials are historical; hiding the outcome until the playback reveal gate is a **presentation choice**, SHALL NOT be described as a security property, and the data SHALL remain downloadable.

### Requirement 4 — Durable records, interruption and recovery
**Priority:** MVP-Must

**User Story:** As a researcher, I want predictions and outcomes to survive failures without any outcome being silently regenerated or any interrupted trial being hidden.

#### Acceptance Criteria
1. THE research database SHALL be a single SQLite file in WAL mode with `synchronous=FULL` for the commit, outcome and reveal transactions.
2. THE commitment row SHALL contain: trial id, session id, sequence number, prediction label, integer fixed-point score, SHA-256 of raw capture payload, feature vector, model artifact and protocol file, a 128-bit random salt, UTC time, monotonic time, run id.
3. THE system SHALL have no code path that updates or deletes commitment, outcome, capture or event rows, and database triggers SHALL reject such statements (tests for both).
4. **Outcome generation:** the REG SHALL draw the bit in memory, persist the outcome row in a durable transaction, and only then allow any other component to read, log, send or display it.
5. THE engine SHALL invoke the REG **immediately** after the commit transaction returns, with no deliberate delay; actual latencies SHALL be recorded (Requirement 5).
6. **Interruption policy** (each case SHALL have a test with fault injection):

| # | Failure point | Action | Terminal status | Primary analysis |
|---|---|---|---|---|
| a | Before commitment (capturing, captured, predicted) | none; mark | `VOID_PRE_COMMIT` (`crash`) | not included |
| b | After commitment, before the draw started | **no RNG call**; mark | `INTERRUPTED_POST_COMMIT` | not included (no outcome) |
| c | During draw or durable persistence | identical to b (the cases are indistinguishable in the record; a discarded in-memory draw may have existed and was never stored, shown or logged) | `INTERRUPTED_POST_COMMIT` | not included |
| d | After outcome durable, before reveal | complete the reveal on restart | `REVEALED` with `recovered_reveal = true` | **included**; sensitivity analysis excludes flagged trials |

7. THE recovery code SHALL NOT call, import or hold a reference to the REG; a test SHALL inject a generator that fails if called and run every recovery scenario.
8. Any post-commit failure that is not a crash (database error, generator error) SHALL be handled as b/c.
9. Interrupted and void trials SHALL remain recorded, counted, listed in the Lab UI, included in bundles and shown in the Showcase; they SHALL NOT be deleted or hidden. A committed trial SHALL NOT be user-discardable.
10. THE reports SHALL show counts of void, interrupted and recovered trials, the committed predictions of interrupted trials, and **worst-case sensitivity bounds** (all-hit / all-miss).
11. THE recovery and exclusion policy (cases a–d, maximum number of attempts, interruption-rate flag threshold, exclusion rules, N defined as revealed trials) SHALL be part of the protocol file and SHALL be locked (hashed and published in the repository) **before the first confirmatory trial**; changes afterwards SHALL mark the confirmatory phase invalid.
12. WHEN the interruption rate exceeds the locked threshold (provisional 10 % of started trials) THEN every report SHALL show a warning and a mandatory disclosure block; the campaign SHALL NOT be automatically invalidated. Provisional confirmatory limits: target 100 revealed trials, at most 130 started trials; both are final only when locked in the preregistration before the confirmatory phase.

### Requirement 5 — Time and clocks
**Priority:** MVP-Must

#### Acceptance Criteria
1. THE authoritative order of events SHALL be a database-assigned, strictly increasing sequence number; timestamps SHALL NOT decide order.
2. EVERY event SHALL store UTC wall time (informational) and a monotonic timestamp together with the run id.
3. THE system SHALL NOT assume monotonic timestamps are comparable across process restarts or reboots; durations SHALL be computed only from same-run values; cross-run durations are null and the trial is flagged `timing_unavailable`.
4. THE system SHALL record, per trial: capture end, commit durable, draw, outcome durable, reveal (each with `seq`, UTC, monotonic, run id) and compute commit→draw and commit→outcome-durable latencies when available.
5. WHEN wall-clock time moves backward or differs from monotonic elapsed time beyond a threshold within a run THEN the system SHALL flag the trial; ordering is unaffected.
6. A property-based test SHALL verify that order checks pass under arbitrary clock jumps and run-id changes and that no cross-run duration is computed.

### Requirement 6 — Random outcome generation
**Priority:** MVP-Must

#### Acceptance Criteria
1. EACH outcome SHALL be one bit from the OS CSPRNG (e.g., Python `secrets`), mapped `0 → RED`, `1 → BLACK`, as fixed in the protocol file.
2. THE REG SHALL NOT use seedable or non-cryptographic generators, accept a seed, pre-generate or cache outcomes.
3. THE REG SHALL be invoked at most once per trial; a repeat call for a trial with a stored outcome returns it without drawing.
4. A mocked-bit-source test SHALL verify the mapping is exact.
5. THE results view SHALL show the observed RED fraction as an informational check with the caveat that small samples cannot detect small generator defects.

### Requirement 7 — ESP32 acquisition (unchanged firmware)
**Priority:** MVP-Must

#### Acceptance Criteria
1. THE adapter SHALL use only behavior observable in the reference firmware: UDP port 4210 with `S`, `E`, `M:<n>`; TCP port 12345 returning lines `ms;value;marker\n`. It SHALL NOT use undocumented commands or formats.
2. Device address and ports SHALL come from a local git-ignored configuration; committed examples contain placeholders only.
3. THE adapter SHALL download only after `E` has been sent and a settle delay elapsed, never during recording.
4. THE adapter SHALL send each UDP command with a bounded retry count, SHALL NOT send `S` again for an already started capture except within that retry sequence, and MAY retry a failed download without sending `S`.
5. THE parser SHALL count malformed lines and pass the count to the quality gate; it SHALL NOT silently drop them.
6. THE system SHALL NOT modify or require changes to the firmware.
7. THE adapter code path SHALL be testable without hardware using fixtures and a mocked socket layer.

### Requirement 8 — Capture freshness (8-bit marker nonce)
**Priority:** MVP-Must

#### Acceptance Criteria
1. THE system SHALL NOT claim global nonce uniqueness (the marker is one byte).
2. THE adapter SHALL choose a per-capture nonce in a reserved range (e.g., 1–254) that **differs from the immediately preceding capture's nonce** and send it with `M:<n>` after `S`.
3. A capture SHALL be accepted as fresh only if: the nonce appears in at least a preregistered fraction of samples; the raw payload hash differs from the preceding capture's; sample count and effective rate pass Requirement 9.
4. THE documentation SHALL record the rationale: the device holds a single buffer, so stale data can only be the immediately preceding capture, which the nonce-differs rule detects deterministically unless another controller shares the device (residual risk listed in Limitations).
5. Phase boundaries SHALL derive from sample index, not additional markers.
6. Tests SHALL cover: stale buffer, equal-nonce selection rejection, empty buffer, partial buffer.

### Requirement 9 — Capture window and pre-commit quality gate
**Priority:** MVP-Must

#### Acceptance Criteria
1. THE window SHALL be 6 s (provisional) at 50 Hz nominal = 300 samples: 2 s baseline (100) + 4 s analysis (200); durations configurable in the protocol file and within the device limit (≤ 11 s).
2. THE window SHALL be the first N samples received; extra samples SHALL be ignored by a deterministic rule defined in the protocol file.
3. THE quality gate SHALL run before prediction and check at least: sample count tolerance; range 0–4095; malformed-line threshold; flat/saturated run threshold; freshness (Requirement 8); effective rate (same-run monotonic duration).
4. IF the gate fails THEN the trial SHALL become `VOID_PRE_COMMIT`; no prediction or outcome is created. The gate applies only before commitment, using locked thresholds.
5. THE complete raw payload SHALL be persisted durably and verbatim (BLOB with SHA-256 and capture metadata) **before any parsing or quality evaluation**; parsing and quality-gate results SHALL be stored separately and SHALL be recomputable from the stored payload and metadata; extra samples, malformed lines and failed captures SHALL remain in the stored payload. Values are unitless ADC counts and no physical units SHALL be claimed.
6. THE number of void trials and reasons SHALL appear in all reports and exports.

### Requirement 10 — Simulated acquisition and separation of data
**Priority:** MVP-Must

**User Story:** As a developer or judge cloning the repository, I want to run the engine without hardware, without confusing it with a real experiment.

#### Acceptance Criteria
1. THE system SHALL define a `SignalSource` interface with ESP32 and Simulated implementations, selected by configuration.
2. THE Simulated source SHALL produce GSR-like integer signals in the ADC range at the nominal rate and SHALL support fault injection (short window, stale payload, malformed lines, saturation). It SHALL use the injected clock (a virtual clock in accelerated runs) so that capture start/stop, event timestamps, ITI and latencies are mutually consistent without real waiting; virtual-time runs SHALL be labelled as such in records and exports.
3. THE simulator SHALL have no access to outcomes or the REG; simulated results are null by construction and SHALL be presented as such.
4. EVERY record SHALL carry `provenance`; a persistent `SIMULATED` banner SHALL appear wherever simulated data are shown.
5. THE database SHALL enforce `confirmatory ⇒ provenance = esp32` and keep child-table provenance equal to the session's.
6. Research statistics SHALL hard-filter `provenance = esp32`; simulated data SHALL NOT be pooled with real data; no hit-rate significance statistics SHALL be shown for simulated data.
7. THE public Showcase SHALL provide **no** way for visitors to execute simulated or real experiments.
8. Playback SHALL preserve the original provenance of the recorded data and is never a source of new records.

### Requirement 11 — Prediction model (simple, local, explainable, reproducible)
**Priority:** MVP-Must

#### Acceptance Criteria
1. THE model SHALL run locally with no network access or paid service.
2. THE model SHALL be a simple interpretable classifier (e.g., regularized logistic regression) over a small documented feature set computed from the window, baseline-corrected with the same trial's 2 s baseline only.
3. THE trained model SHALL be stored as a versioned **JSON artifact** (coefficients, preprocessing, feature spec, training metadata), content-hashed; inference SHALL not require scikit-learn or pickle.
4. THE model SHALL output a label and a score; the tie rule SHALL be deterministic and defined in the protocol file.
5. Hashed records (commitment, prediction, features) SHALL contain only integers and strings (no floating-point values); P(RED) is derived for display.
6. GIVEN a committed trial, re-running feature extraction and inference from the stored window and artifact SHALL reproduce the identical committed prediction on Windows and Linux (bit-identical); cross-language (browser) reproducibility of the score from stored features is required (Requirement 23), reproducibility of feature extraction in the browser is MVP-Should.
7. THE UI SHALL show feature values and per-feature contributions for each prediction.
8. Feature names and UI text SHALL be descriptive of the signal only and SHALL NOT imply emotion, deception, intention or precognition.
9. THE Predictor input type SHALL consist only of the current window and the model artifact.

### Requirement 12 — Training, freezing and independent confirmation
**Priority:** MVP-Must

#### Acceptance Criteria
1. THE workflow SHALL be: (1) **protocol lock** before the first training trial; (2) **training phase** (target 100) with model fitting allowed; (3) **model freeze** producing a hashed artifact; (4) **confirmatory phase** (target 100 revealed trials) using only the frozen model.
2. THE protocol file SHALL contain: hypothesis, outcome mapping, window and timing, ITI, QC thresholds, nonce fraction, features, model family and hyperparameter policy, tie rule, planned N, maximum attempts, interruption policy (Requirement 4.6, 4.11), exclusion rules, primary test, α, reporting rules for incomplete data.
3. THE system SHALL refuse to start the confirmatory phase without a protocol lock and a model freeze, and refuse model fitting after the freeze.
4. THE confirmatory phase SHALL use no refitting, recalibration or feature changes.
5. ANY internal validation on training data SHALL be time-ordered (forward chaining or blocked); random k-fold SHALL NOT be used.
6. Normalization parameters SHALL derive only from training data or the same trial's baseline.
7. Training and confirmatory results SHALL NOT be pooled in the primary analysis; hardware-validation recordings SHALL NOT enter either.
8. THE confirmatory phase SHALL close automatically at N revealed trials or at the maximum number of attempts; afterwards no further confirmatory trials are accepted.
9. Training reads only revealed training-phase trials from closed sessions that ended before the freeze.
10. Protocol-lock and model-freeze hashes SHALL be recorded and the owner SHALL commit them to the public repository at creation (documented process step).

### Requirement 13 — Statistics and reports at any N
**Priority:** MVP-Must

#### Acceptance Criteria
1. THE **confirmatory report** SHALL be: hit rate of the frozen model on revealed confirmatory trials; two-sided exact binomial test against 0.5 at α = 0.05; Clopper–Pearson 95% CI.
2. THE **exploratory report** SHALL be available for any phase and any N ≥ 1 (including N = 0 handled gracefully), showing counts, hit rate with exact CI, baselines, void/interrupted/recovered counts and limitations, labelled "exploratory; not pre-specified; no inferential claim".
3. IF the confirmatory phase has fewer than N revealed trials THEN the report SHALL state **"INCOMPLETE — no confirmatory inference"** and show descriptive counts and CI only, with no p-value or conclusion (decision D-6).
4. THE report SHALL show N, hits, hit rate, CI, p-value (confirmatory only), void/interrupted/recovered counts and sensitivity bounds, provenance, and one of: "evidence against H0 at α = 0.05" or "no evidence against H0", plus the statement that a non-significant result with this N is not evidence of absence.
5. **Power statement (mandatory in the UI, README and Showcase):** with 100 confirmatory trials the test rejects H0 only if hits ≥ 61 or ≤ 39; approximate power is ~13% for a true hit rate of 55%, ~46% for 60% and ~83% for 65% (normal approximation, to be verified by a test); the planned 100 + 100 trials are **insufficient to establish small effects with useful statistical power**; about 780 trials would be needed for 80% power at 55%.
6. ONLY the frozen-model hit rate is inferential; baselines and other metrics are descriptive.
7. ALL reported numbers SHALL be computed by one analysis module from stored records; the Showcase numbers SHALL be recomputed at build time from published records and compared with the Lab report (mismatch fails the build).
8. Statistics SHALL be covered by tests, including property-based: exact p-value against reference values, CI coverage, monotonicity, and a Monte-Carlo check that the false-positive rate under simulated H0 is ≤ α.
9. Running statistics in the Lab during the confirmatory phase SHALL be labelled "descriptive only; N is fixed".
10. NEGATIVE and inconclusive results SHALL have the same prominence and format as positive ones.

### Requirement 14 — Baselines and honest claims
**Priority:** MVP-Must

#### Acceptance Criteria
1. THE report SHALL compute deterministic baselines from stored data: always-RED, always-BLACK, alternating, previous-outcome, training-majority (no commitment needed since they depend on earlier data only).
2. THE report SHALL show model and baselines side by side, marked descriptive.
3. THE UI and documentation SHALL state that H0 is the expected result, that GSR is a general arousal-related signal without validated link to emotion, deception or foresight, and that precognition is not assumed.
4. THE UI SHALL NOT show phrases such as "precognition detected" in any state.
5. THE README SHALL include Limitations: power, single device/few participants, provisional parameters, device limitations, evidence limits (Integrity scope C), simulated data null by construction.

### Requirement 15 — Carryover control (minimal)
**Priority:** MVP-Must (design controls); diagnostics MVP-Should

#### Acceptance Criteria
1. THE protocol SHALL enforce a minimum ITI (provisional 10 s, reveal → next capture); measured ITI stored per trial.
2. Features SHALL use baseline correction from the same trial's 2 s baseline.
3. THE live participant screen SHALL NOT display the live GSR trace; reveal/feedback format SHALL be identical for all trials.
4. EACH trial SHALL store the previous trial's outcome and hit/miss as covariates.
5. THE documentation SHALL state that 10 s may be shorter than electrodermal recovery in some people; the parameter is reviewed during hardware validation (Requirement 36).

---

## Part II — Laboratory application

### Requirement 16 — Lab application sections
**Priority:** MVP-Must (tiers as marked)

**User Story:** As a researcher, I want one coherent application to connect hardware, run sessions, train models and analyze results.

#### Acceptance Criteria
1. **Laboratory (Must):** device status; connectivity self-test using documented commands only; operator-only viewer of the last captured windows with quality-gate results; device lease preventing simultaneous Laboratory/Experiment use. **(Should):** lab recordings list and management.
2. **Experiment (Must):** session setup (phase, provenance, protocol); protocol/freeze status; trial runner with full-screen participant display (no live trace, no outcome before reveal); commit/seal/reveal visualization showing the commit hash; event log; playback of local sessions.
3. **AI Studio (Must):** feature table; training (training phase, before freeze only); model registry with versions and status `candidate`/`frozen`; freeze action; per-prediction explanation; baseline comparison.
4. **Research (Must):** session and trial history including void/interrupted/recovered trials; exploratory and confirmatory reports; export wizard (Requirement 17–18); integrity verification via CLI (**Must**) and page (**Should**).
5. THE Lab UI SHALL display provenance and phase banners at all times and clear messages for device failure, void trial, interruption and recovery.
6. THE API contract SHALL be typed and frontend types generated or validated against one schema.

---

## Part III — Publication

### Requirement 17 — Approved Research Export (bundle)
**Priority:** MVP-Must

**User Story:** As a researcher, I want to publish authentic completed experiments without exposing private data.

#### Acceptance Criteria
1. THE bundle SHALL contain: `manifest.json` (bundle id, schema version, software commit, sessions, protocol/model hashes, counts, file hashes, approval record, consent reference hash, data license, limitations text, `supersedes`), protocol, models, sessions, trials, events, chain, captures (verbatim payloads and parsed samples), features, predictions, commitments, outcomes, reveals, report, recordings.
2. THE exporter SHALL use **allow-list serialization**: device identifiers, addresses, host names, local paths, free-text notes and participant names SHALL not exist in the schema.
3. ONLY whole closed sessions SHALL be exportable, with every trial (including void, interrupted and recovered ones); selective exclusion of trials SHALL be impossible.
4. ORIGINAL UTC timestamps and sequence numbers SHALL be preserved.
5. A published bundle SHALL be immutable; corrections SHALL be new bundles with `supersedes`; superseded bundles SHALL be visibly marked, not removed.
6. Hashed records SHALL contain only integers and strings and SHALL use the canonical JSON specified in the design. THE manifest SHALL list every bundle file except `approval.json` with its SHA-256; `bundle_sha256` SHALL be the SHA-256 of the canonical manifest and the bundle id SHALL derive from it; `approval.json` SHALL reference `bundle_sha256` and lie outside the manifest, so that no hash depends on itself.
7. Every session in a bundle SHALL declare its provenance; bundles with `simulated` sessions SHALL be classed as Engineering content (Requirement 25) and never mixed with real sessions in statistics.

### Requirement 18 — Publish-check and approval
**Priority:** MVP-Must

#### Acceptance Criteria
1. THE Lab `publish-check` SHALL validate: schema and allow-list conformance; hash and chain verification; completeness (no open sessions, counts consistent); provenance rules; consent references; **deny-string scan** (Wi-Fi network name, passwords, host names, private-address patterns, participant names; list kept in a local git-ignored file); recomputation of statistics equal to the Lab report. Any failure SHALL block export.
2. THE export SHALL require an explicit recorded human approval (approver, time, bundle hash, scope) before the bundle is written to the publish location.
3. Bundles SHALL enter the public repo only under `showcase-data/` through a reviewed pull request (CODEOWNERS).
4. CI `bundle-verify` SHALL repeat the checks, including a deny-string list supplied as a CI secret.
5. THE Showcase build SHALL fail on any bundle that fails verification or on a development fixture in a release build.

### Requirement 19 — Pseudonymization, consent and privacy
**Priority:** MVP-Must (consent record when anyone besides the owner is recorded)

#### Acceptance Criteria
1. Participants SHALL appear only as pseudonyms; the mapping SHALL remain in the Lab.
2. THE MVP assumes one participant (the author); the schema SHALL allow more. Publishing sessions, statistics and waveforms SHALL require a separate, explicit, recorded public-disclosure consent for every participant in the bundle (reference hash in the manifest; the consent document itself is not published); until recorded, the export SHALL be blocked and no real data published.
3. THE Showcase SHALL carry a privacy note describing what is published, the absence of cookies/accounts/analytics, and the removal procedure (superseding bundle and redeploy).
4. THE Showcase SHALL not set cookies or load third-party resources (fonts, scripts, analytics).
5. A data license SHALL be declared in each manifest (decision D-11).

### Requirement 20 — Integrity data, hash chain and verifiers
**Priority:** MVP-Must (record hashes, per-session chain, offline verifier, browser checks); MVP-Should (browser statistics and feature re-run)

#### Acceptance Criteria
1. THE system SHALL store SHA-256 hashes of payloads, feature vectors, models, protocols and commitment records, and a per-session hash chain over event, commitment, outcome and reveal records, with a chain head in the manifest.
2. THE offline verifier (`verify-bundle`) SHALL recompute hashes, chain, ordering invariants (Requirement 2.8), sequence gaps, file hashes, the prediction re-run, and the statistics, and SHALL report results per category (Requirement 23).
3. THE documentation SHALL state precisely what verification establishes and does not establish (Integrity scope B and C). A chain head is a meaningful reference for detecting modification only if obtained independently of the bundle.
4. Tests SHALL include tampered fixtures (modified record, reordered events, altered payload, altered model, swapped chain, altered manifest or approval, extra or missing file) that the verifiers detect.
5. THE canonical encoding used for hashing SHALL be implemented identically in Python and TypeScript (ASCII-only output with fully specified escaping, including Unicode, DEL and astral characters, and rejection of floats) and SHALL be verified by shared golden test vectors that both test suites load.

---

## Part IV — Public Showcase

### Requirement 21 — Static, read-only Showcase
**Priority:** MVP-Must

**User Story:** As a judge, I want an interactive research showcase that works without hardware or accounts.

#### Acceptance Criteria
1. THE Showcase SHALL be a static single-page application with hash-based routing and published data under `/data/…`, hostable from any static server; no server-side application code runs.
2. THE data builder (`build-showcase`, Python, CI/dev only) SHALL verify bundles and generate: a catalog, per-trial JSON (timeline, commitment, prediction, features, explanation, outcome record, proof data), verbatim payload files, model artifacts, precomputed statistics and baselines, downsampled waveforms, a build verification report and downloadable bundle archives with SHA-256 files.
3. THE browser SHALL verify the SHA-256 of every fetched data file against the manifest; on mismatch it SHALL display an error and refuse to display the data.
4. THE Showcase SHALL not use cookies, accounts, forms, uploads, or server-side visitor state.
5. THE web server SHALL allow only `GET`/`HEAD`, send security headers (CSP, `X-Content-Type-Options`, `Referrer-Policy`, `frame-ancestors 'none'`) and immutable cache headers for hashed assets.
6. THE Showcase SHALL work without internet access when served locally from the same build (offline fallback).
7. THE Showcase SHALL state on the landing page that it presents recorded experiments, that visitors cannot take part, and what that means for interpretation.

### Requirement 22 — Historical playback
**Priority:** MVP-Must

**User Story:** As a judge, I want to replay a completed real experiment and see the recorded sequence.

#### Acceptance Criteria
1. Playback SHALL be a pure function of the recorded timeline and the playhead; it SHALL contain no randomness, SHALL NOT draw or regenerate an outcome, and SHALL perform no write; a lint rule SHALL forbid `Math.random` and `crypto.getRandomValues` in the playback module.
2. Playback SHALL preserve the recorded event order, sequence numbers, original UTC timestamps and results.
3. Controls SHALL include play, pause, resume, step to next/previous event, scrub, and speed (0.5×–8×), all keyboard-operable, with deep links to a trial and event.
4. EVERY playback screen SHALL display a `HISTORICAL PLAYBACK` banner with the recording date and the sentence that no new random event is generated, the provenance chip, **original record time and `seq`** and **playback time** as two separate clocks.
5. THE commit→draw transition MAY be rendered in slow motion, labelled "not to scale", beside the recorded latency; the UI SHALL not present the visual duration as a recorded duration.
6. THE recorded outcome SHALL be shown only after the user presses "Show recorded outcome" at the reveal gate, with the wording that it is being shown, not generated.
7. Skipping the inter-trial interval SHALL be labelled as skipping.
8. Property-based tests SHALL assert: playback state depends only on `(timeline, playhead)`; scrubbing never reorders events; no state exposes the outcome before the gate; no network write occurs.

### Requirement 23 — Proof Panel
**Priority:** MVP-Must

**User Story:** As a skeptical viewer, I want to see exactly what the recorded evidence does and does not establish.

#### Acceptance Criteria
1. THE Proof Panel SHALL present five separate categories: **(1) consistency of recorded events; (2) detection of modifications; (3) reproducibility of prediction and calculations; (4) independent evidence, where available; (5) limitations of operator-controlled evidence**.
2. Category 1 SHALL show, computed from the data, the sentence "According to the record, the prediction was committed at seq N and the outcome was generated at seq N+1, x ms later," with ordering checks.
3. Category 2 SHALL recompute in the browser (WebCrypto) the commit hash, payload hash, manifest file hashes and the chain up to the trial.
4. Category 3 SHALL recompute in the browser the model score from the stored features and compare with the committed prediction (Must); show the build-time Python re-run of features and statistics (Must); recompute feature extraction and statistics in the browser (Should); and show the offline `verify-bundle` instructions.
5. Category 4 SHALL list only available independent items (e.g., third-party-recorded publication times of hashes, hardware video) with their limits; where none apply it SHALL say so.
6. Category 5 SHALL always display a fixed statement: the operator controls hardware, software, database, bundle and publication; remote viewers cannot verify physical acquisition.
7. THE panel SHALL NOT show a single combined "verified" indicator, SHALL NOT claim that a local hash chain or Git history independently proves a physical experiment, and SHALL show per-category status.
8. Verifier tests with tampered fixtures SHALL show failures in the correct category.

### Requirement 24 — Showcase sections
**Priority:** MVP-Must (tiers as marked)

#### Acceptance Criteria
1. **Laboratory:** recorded real waveforms, acquisition parameters, quality-control results, generic device/acquisition metadata (no addresses or identifiers); no device controls. (Should) a sensor-responsiveness recording labelled "not an experiment".
2. **Experiment:** catalog of authentic sessions (phase, N, dates, provenance, interruption counts); trial selection; playback (Requirement 22) with the Proof Panel (Requirement 23).
3. **AI Studio:** model versions and status, features, coefficients, per-trial explanation, training/validation results, baseline comparison; no training or modification controls.
4. **Research:** per-session and per-bundle statistics according to Requirement 13 (default filter: real data), exact CIs, power statement, limitations, interruption disclosure with sensitivity bounds, provenance, and approved bundle downloads.
5. A "How to verify" page SHALL describe the technical verification workflow (Requirement 26) and clearly distinguish it from a physiological experiment.

### Requirement 25 — Engineering (simulated) content
**Priority:** MVP-Should

#### Acceptance Criteria
1. THE Showcase MAY include pre-recorded simulated bundles demonstrating the state machine, fault handling and crash-interruption cases, played back with the same engine.
2. THIS content SHALL live in a separate navigation area and URL namespace with a distinct visual treatment and the banner "SIMULATED — NOT A PHYSIOLOGICAL EXPERIMENT".
3. NO hit-rate or significance statistics SHALL be shown for simulated content.
4. A live server-side sandbox SHALL NOT be provided (Post-MVP).

---

## Part V — Verification, compliance and delivery

### Requirement 26 — Independent technical verification and automated testing
**Priority:** MVP-Must

**User Story:** As a developer or judge who clones the repository, I want to verify the engineering claims without hardware.

#### Acceptance Criteria
1. THE repository SHALL provide a single documented command for Windows PowerShell and Linux shell (`scripts/verify`) that creates a pinned environment and runs: the automated tests; `verify-demo` (a complete **simulated** session in a temporary directory with training, freeze, confirmatory phase, injected faults and crash scenarios, followed by bundle export and verification); and `verify-bundle` on published bundles.
2. THE verification SHALL print a summary table with check ids traceable to requirements and write `technical-verification-report.html/json` whose first line is "TECHNICAL VERIFICATION — SIMULATED DATA — NOT A PHYSIOLOGICAL EXPERIMENT".
3. THE verification SHALL demonstrate, with tests:
   - state-machine correctness (property-based, arbitrary command and fault sequences; every trial ends in exactly one terminal state);
   - prediction committed before outcome generation (adversarial insert rejected; `seq` ordering on every trial);
   - predictor has no access to future outcomes (import boundary; instrumented store; a deliberately leaky predictor double is rejected; predictions unchanged when the outcome table is poisoned);
   - independent random generation (generator receives no prediction/window/model; exact mapping; statistical canaries with their limited power stated);
   - recovery never fabricates outcomes (Requirement 4.7);
   - correct result calculation (hit/miss rules, exact binomial against reference values, CI coverage, report recomputation equals stored report);
   - separation of real, replay and simulated data (database constraints, builder and report refusals, provenance of published bundles).
4. THE test suite SHALL run on Windows 10 and Linux without hardware or network, in CI on both; the fast subset SHALL complete in under 60 seconds (Monte-Carlo tests runnable separately).
5. THE suite SHALL include property-based tests for state machine, event ordering under injected failures, clock jumps, parser round-trips, canonical encoding determinism, binomial properties, and playback (Requirement 22.8).
6. THE verification SHALL not require Node.js; frontend tests run in a separate documented command.

### Requirement 27 — Competition compliance
**Priority:** MVP-Must

#### Acceptance Criteria
1. THE repository SHALL be public on GitHub, include an MIT `LICENSE` file detectable in the repository About section, contain all source, assets and instructions required to run the project, and contain a tracked `/.kiro` directory at the repository root; **no ignore rule SHALL include `.kiro`**.
2. THE README SHALL contain a "Pre-existing work" section disclosing the earlier ESP32 firmware and Python logger (not copied; the protocol is re-implemented from the documented behavior) and the hardware; whether a sanitized firmware copy is included is decision D-9.
3. THE README SHALL document the hardware (description and wiring/protocol summary without credentials) and the owner's plan if the sponsor requests physical access (decision D-12).
4. THE submission SHALL include: public Showcase URL, public YouTube video under 3 minutes showing the project functioning (including hardware footage), text description, Kiro write-up, selected category (proposal: Frankenstein), repository URL.
5. THE video SHALL contain no copyrighted music or third-party marks without permission.
6. THE Showcase and any test route SHALL be accessible free of charge and without restriction (no login, quota, or geographic blocking) until the judging period ends (Requirement 31).
7. A dependency, font and asset license check SHALL be part of CI or release review.
8. THE team SHALL re-verify the official rules and eligibility before submission.

### Requirement 28 — Local environment (Windows 10)
**Priority:** MVP-Must

#### Acceptance Criteria
1. THE Lab SHALL run natively on Windows 10 with Python 3.12 and Node.js 22, without Docker, cloud services or network access (except the ESP32 LAN).
2. Documented PowerShell scripts SHALL cover `dev`, `test`, `lint`, `build`, `lab`, `showcase-local`, `publish-check`, `export`.
3. THE Showcase SHALL be previewable locally from the same static build.
4. Configuration SHALL be environment variables and a git-ignored `.env.local`; a committed `.env.example` SHALL contain placeholders only.
5. THE database SHALL have versioned migrations.

### Requirement 29 — Hosting and deployment (Hetzner VPS)
**Priority:** MVP-Must

**User Story:** As a project owner, I want the Showcase hosted in isolation from Museum Puzzles with minimal resources.

#### Acceptance Criteria
1. BEFORE the first deployment the owner SHALL complete and record a read-only inspection of the VPS (OS, resources, Docker/Compose, owner of ports 80/443, certificate method, DNS control, firewall, deploy user, monitoring, domain and contract validity); results SHALL be summarized in the architecture documentation.
2. THE Showcase SHALL be served by one static web-server container (default; variants in the architecture document) in its own Compose project, own network and unique names, publishing only on `127.0.0.1:<port>`; it SHALL not bind host ports 80/443.
3. THE container SHALL have a read-only root filesystem, no volumes, non-root user, dropped capabilities, `no-new-privileges`, memory/CPU/PID limits, log rotation and a health check.
4. HTTPS SHALL be terminated at the existing edge (or an equivalent that does not interfere with other projects) with HTTP→HTTPS redirect and a dedicated hostname.
5. THE deployment SHALL change other projects' configuration only by adding one reviewed route/vhost, validated before reload.
6. NO ESP32 ports, private databases, unpublished data, admin routes or model-training operations SHALL exist on the server.
7. Abuse protection SHALL be limited to connection/request rate limits at the web server with limits generous enough not to impede judges.

### Requirement 30 — CI, release and rollback
**Priority:** MVP-Must

#### Acceptance Criteria
1. CI (GitHub Actions) SHALL run on every push/PR: forbidden-path and secret scan, lint, type checks, backend tests on Windows and Linux, frontend tests, the technical verification (`verify-demo`), `showcase-guard` (Requirement 1.3–1.4) and, for changes under `showcase-data/`, `bundle-verify`.
2. A tag `vX.Y.Z` SHALL trigger build of the Showcase image, a smoke test (pages and data load, a data file hash-checks, non-GET → 405, security headers present) and a GitHub release listing the image digest, bundle ids and hashes.
3. PRODUCTION deployment SHALL NOT occur automatically on ordinary pushes; it SHALL occur only for a tagged release through a gated process (protected environment with required reviewer, or a manual run of the same script) (decision D-4).
4. THE deploy script SHALL pull by digest, start the container, run smoke checks and automatically roll back to the previous digest on failure; `current` and `previous` releases SHALL be recorded.
5. ROLLBACK SHALL be a redeploy of a previous digest (no data migration) and SHALL be rehearsed once before submission.

### Requirement 31 — Availability during judging
**Priority:** MVP-Must

#### Acceptance Criteria
1. THE Showcase SHALL remain available at the submitted URL until at least **Jan 29, 2027, 1:00 pm PT** (value from the rules; re-verify), with a planned buffer to Feb 28, 2027.
2. AFTER submission only availability-critical fixes SHALL be deployed; a release freeze tag SHALL mark the submitted state.
3. THE owner SHALL confirm that the domain registration, DNS, VPS contract and TLS renewal cover the period, and SHALL set reminders.
4. AN external uptime check SHALL monitor the public URL.
5. THE README SHALL state the permanent URLs.
6. AN optional static mirror MAY be provided (MVP-Should) because the build is host-agnostic.

### Requirement 32 — Laboratory backups
**Priority:** MVP-Must

#### Acceptance Criteria
1. THE research DB SHALL be backed up nightly using the SQLite backup API to a second location chosen by the owner (decision D-8).
2. EACH backup SHALL pass `PRAGMA integrity_check`; a restore SHALL be rehearsed once before the confirmatory phase.
3. Frozen models and recordings SHALL be included in backups.

### Requirement 33 — Secrets and repository safety
**Priority:** MVP-Must

#### Acceptance Criteria
1. `.gitignore` SHALL exist **before** `git init` and SHALL exclude: `_reference/`, local environment files, secrets, databases, private measurements, backups, exports, verification output, participant and consent data, and unapproved local model artifacts; it SHALL NOT exclude `.kiro` or `showcase-data/`.
2. NO Git initialization, staging, commit, push or publication SHALL occur without explicit owner approval.
3. A pre-commit hook and CI SHALL block forbidden paths and credential patterns.
4. THE repository, bundles, images, logs and documentation SHALL contain no Wi-Fi credentials, network names, private addresses or participant names.
5. THE owner has decided not to rotate the Wi-Fi password in the legacy firmware (accepted risk, recorded in `docs/OPEN_ISSUES.md`); protection SHALL rely on exclusion rules, hooks, CI scans, the deny-string list, and never copying the original file.
6. THE legacy reference files SHALL never be committed.

### Requirement 34 — Kiro methodology
**Priority:** MVP-Must (judging criterion)

#### Acceptance Criteria
1. THE project SHALL follow `requirements.md → design.md → tasks.md`, each approved by a human before the next.
2. `.kiro/steering/` SHALL contain steering files covering: scientific integrity rules; honest-claims wording; publication and secrets rules; Windows/Linux conventions.
3. `.kiro/hooks/` SHALL contain at least: run ordering/confidentiality/leakage tests on save of core modules; forbidden-path and secret check before commit; confirmation before editing the locked protocol, frozen model, database constraints or `showcase-data/`.
4. AUTOMATED and property-based tests SHALL be used (Requirement 26).
5. A continuous Kiro usage log (`docs/KIRO_USAGE.md`) SHALL be kept, covering the topics the rules ask for (specs, steering, hooks, property-based testing, custom agents, MCP/powers if used) and what each changed in the build.
6. MCP is optional and SHALL be used only if justified; custom agents are optional (decision D-16).
7. MAJOR architecture and methodology decisions SHALL be recorded as ADRs and approved by a human.

### Requirement 35 — Design quality and accessibility
**Priority:** MVP-Must

#### Acceptance Criteria
1. THE UI SHALL follow a professional scientific design (not Halloween-themed): shared design tokens, light and dark themes, restrained motion with a reduced-motion mode, self-hosted open-licensed fonts.
2. RED and BLACK SHALL be distinguishable by text label and shape in addition to color.
3. Core flows SHALL be keyboard-operable; interactive elements SHALL have accessible names; contrast SHALL target WCAG 2.2 AA.
4. Automated accessibility checks SHOULD run in CI (MVP-Should); the project SHALL NOT claim full conformance without an expert audit.
5. THE Evidence Tape (signal, protocol events, proof) SHALL be the primary visual for trial playback.

### Requirement 36 — Hardware validation
**Priority:** MVP-Should (if skipped, parameters stay explicitly provisional and the README says so)

#### Acceptance Criteria
1. BEFORE the protocol lock a short validation session on the real ESP32 SHALL measure: effective sample rate over 6 s windows, download latency, rate of failed/stale captures, end-to-end latency, signal plausibility (including a sensor-responsiveness recording).
2. THE result SHALL be a written note and, if needed, revised window, baseline split, ITI and gate thresholds.
3. VALIDATION data SHALL NOT be used for training or confirmatory analysis; they MAY be published as Laboratory content.
4. THE protocol lock SHALL record whether validation was performed.

### Requirement 37 — Early real experiment and exploratory reporting
**Priority:** MVP-Must

**User Story:** As a project team, we want authentic data early and valid exploratory reports without waiting for hundreds of trials.

#### Acceptance Criteria
1. As soon as the engine and the ESP32 adapter exist, THE system SHALL support a minimal real exploratory session (target ≈ 20 trials, by roughly Nov 19) using a protocol labelled exploratory, with a trivial baseline predictor if no model is yet trained.
2. THE exploratory report (Requirement 13.2) SHALL work for that session and be exportable as a bundle.
3. THE roadmap SHALL not depend on completing the confirmatory campaign to produce a Showcase with authentic data.
4. IF the confirmatory dataset is incomplete at publication THEN this SHALL be reported transparently (Requirement 13.3).

---

## MVP-Should (cut first)

| ID | Item |
|---|---|
| S1 | Browser re-run of feature extraction and statistics in the Proof Panel (Requirement 20/23 Should parts) |
| S2 | Engineering (simulated) bundles on the Showcase (Requirement 25) |
| S3 | Static mirror (e.g., GitHub Pages) for availability |
| S4 | Fake-ESP32 protocol server for integration tests |
| S5 | Lab recordings management; integrity page in the Lab UI |
| S6 | Carryover diagnostics (lag-1 autocorrelation, previous-outcome control, time trend) |
| S7 | Label-permutation control on training data |
| S8 | Synthetic benchmark (null and planted-effect data, separate from the trial engine) |
| S9 | Automated accessibility checks in CI; Playwright smoke test |
| S10 | Sensor-responsiveness recording as Laboratory content |
| S11 | Hardware validation session (Requirement 36) |
| S12 | Custom Kiro agent (e.g., integrity reviewer) |

## Post-MVP

| ID | Item |
|---|---|
| P1 | Firmware extension (sequence counter, ACK, device timestamps, streaming) |
| P2 | Live streaming waveform (operator-only) |
| P3 | External timestamping (RFC 3161, OpenTimestamps) and external randomness beacons |
| P4 | Dummy-load / no-participant hardware negative-control sessions |
| P5 | Sequential or Bayesian analysis |
| P6 | Multiple participants with hierarchical analysis |
| P7 | Additional signals or outcome types |
| P8 | Parallel human guess as behavioral baseline |
| P9 | Calibrated physical units (µS) |
| P10 | Server-side Showcase API or live in-memory sandbox |
| P11 | "What-if" explorer on the frozen model |

---

## Open decisions (none resolved silently)

| ID | Decision | Proposal / note |
|---|---|---|
| D-1 | Hostname/subdomain and DNS control | Dedicated subdomain [VERIFY] |
| D-2 | Hosting variant | Container behind the existing edge; fallback: static directory in existing Nginx; optional Pages mirror |
| D-3 | Edge integration | Edge terminates TLS and forwards to `127.0.0.1:<port>` |
| D-4 | Deployment path | Tagged release + gated manual/`workflow_dispatch`, or fully manual |
| D-5 | Interruption parameters | Maximum attempts and interruption-rate flag threshold — set in the protocol before confirmatory |
| D-6 | Incomplete confirmatory reporting | Descriptive counts + CI only; no p-value or conclusion |
| D-7 | Publication scope and consent | All completed sessions, clearly labelled; participants = owner/consenting team; waveforms included |
| D-8 | Research DB backup location | Owner's choice of second location |
| D-9 | Sanitized firmware copy in repo | Recommended only after approval and a secrets scan |
| D-10 | Competition category | Frankenstein (theme-fit risk noted) |
| D-11 | Data license | CC BY 4.0 (to confirm) |
| D-12 | Sponsor request for physical hardware access | Owner to decide whether a device can be provided |
| D-13 | Scientific parameters: QC thresholds, nonce fraction, tie rule, features and hyperparameters, N (100 + 100), ITI (≥ 10 s), window (6 s) | Provisional until hardware validation, then locked in the protocol file |
| D-14 | Prediction display to the participant | At reveal together with the outcome (proposal) |
| D-15 | Engineering bundles on the Showcase | Optional (MVP-Should) |
| D-16 | Custom Kiro agent / other Kiro features | Optional; MCP not required |
| D-17 | Eligibility under the rules | Owner to verify (rules §3) |

## Key risks

| # | Risk | Mitigation |
|---|---|---|
| 1 | Power: 100 + 100 trials cannot detect small effects | Stated in Req. 13.5; emphasis on methodology and transparency |
| 2 | No authentic data in time | Early real experiment (Req. 37), exploratory reports, contingency |
| 3 | Judges cannot verify physical authenticity | Proof Panel limits (Req. 23), hardware video, open data |
| 4 | Sponsor hardware-access request | Documentation, D-12, software verification without hardware (Req. 26) |
| 5 | Theme-fit with a non-Halloween design | Category narrative; write-up |
| 6 | Credentials/legacy files leak into the public repo | Req. 33 |
| 7 | Playback misread as a live random event | Req. 22 |
| 8 | Showcase outage during judging; shared VPS conflicts | Req. 29–31 |
| 9 | Interrupted trials erode the confirmatory sample | Req. 4 locked policy |
| 10 | Cross-language hash mismatch | Integers and strings only; golden-vector tests |
| 11 | Scope in 27 days | Tiering, cut line (architecture §10) |

### Milestones
The schedule is in `docs/ARCHITECTURE_PROPOSAL.md` §10 (M0 decisions Nov 7–9; M1 spec and static Showcase skeleton deployed Nov 10–12; M2 engine Nov 12–16; **M3 first real experiment Nov 15–19**; M4 AI/publication/playback Nov 18–24; protocol gate Nov 25; M5 campaign and polish Nov 25–Dec 1; M6 release Dec 1–3; submission by Dec 4, 14:00 PT).
