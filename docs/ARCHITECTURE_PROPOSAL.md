# Intuition Lab 1.0 — Architecture (Baseline v0.3)

**Status:** ARCHITECTURE BASELINE v0.3 — incorporates the owner's preliminary approval and corrections A–F. Pending final owner sign-off on the open decisions in §12. No implementation exists.
**Date:** 2026-11-07 · **Project root:** `C:\f\proj\kiro\hak` (also the future Git repository root)
**Companion:** `.kiro/specs/intuition-lab/requirements.md` (v0.3, aligned with this document).

## 0. Orientation

### 0.1 What changed from v0.2
| # | Change |
|---|---|
| A | **No artificial delay** between prediction commitment and outcome generation. The outcome is drawn immediately after the commit transaction returns; actual timestamps and latency are recorded. Playback may visually slow the transition but must show recorded values and both clocks. |
| B | **The public Showcase is a static site** (Vue 3 build + published JSON bundles + Nginx). No permanent Python/FastAPI container in production. FastAPI remains in the Local Laboratory only. §7.2 contains the comparison. |
| C | **Independent technical verification workflow** that anyone can run after cloning the repository (tests + simulated end-to-end run + offline bundle verification), clearly separated from a physiological experiment (§6). |
| D | **Crash recovery rewritten:** recovery never generates, regenerates or substitutes an outcome. Interrupted trials stay recorded and disclosed; the recovery and exclusion policy is locked before confirmatory data collection (§3.5). |
| E | **Evidence claims restated** around five distinct categories; no claim that a local hash chain or Git history independently proves a physical experiment (§5). |
| F | **Competition readiness** re-planned against the official rules; early real hardware experiment on the critical path; exploratory reports at any N (§9, §10). |
| — | Halloween theme dropped: professional scientific visual design. MIT license. No mandatory MCP. |

### 0.2 Verified competition facts (official rules page, read 2026-11-07)
Source: [Kiroween 2026 Official Rules](https://kiroween.devpost.com/rules). Content paraphrased; **re-check the page before submission, as rules may change.**
- Submission period ends **Dec 4, 2026, 2:00 pm Pacific Time** (= 22:00 UTC). Judging period: **Dec 16, 2026 – Jan 29, 2027, 1:00 pm PT** (= 21:00 UTC). Winners announced around Feb 3, 2027. No extensions.
- The working project must be accessible **free of charge and without restriction** to the sponsor, administrator and judges **until the judging period ends**.
- Public GitHub repository with all source, assets and instructions; an open-source license file detectable at the top of the repo page; the **`/.kiro` directory at the repo root must be present and must not be ignored**.
- Demo video **under 3 minutes**, public on YouTube, showing the project functioning; no copyrighted music/third-party marks without permission.
- A write-up on how Kiro was used (specs, hooks, steering, custom agents, MCP, property-based testing, powers, etc.).
- Categories: Resurrection, Frankenstein, Skeleton Crew, Costume Contest. Stage One checks that the project reasonably fits the theme and applies the required tools; Stage Two scores five equally weighted criteria: Potential Impact, Technological Implementation (use of Kiro), Design, Innovation/Idea, Presentation.
- **New projects only:** work must be built during the submission period; **pre-existing code or work must be disclosed**.
- For software on proprietary or non-widely-available hardware, the sponsor **may require physical access to the hardware** on request; failure to provide access to test may lead to disqualification.
- Team size is at most 3; eligibility rules (excluded jurisdictions etc.) are in §3 of the rules and are **for the owner to verify**.
Implications are handled in §9.4 and the risks in §12.4.

### 0.3 Conventions and reference facts
- **[VERIFY]** = could not be checked from this workspace. Tiers: **Core**, **Plus**, **Stretch**.
- Honesty constraint: the hypothesis is not assumed; the null is the expected result; nothing here requires or implies a positive finding.
- Reference files (read): firmware — UDP 4210 (`S`, `E`, `M:<n>`, no replies), TCP 12345 (whole-buffer dump `ms;value;marker`), 50 Hz nominal, 600 samples (12 s), 12-bit values, nominal timestamps, 8-bit marker; legacy logger — lottery task, wall-clock timestamps, non-cryptographic `random`, silent skipping of bad lines, gapped live mode. The firmware contains hard-coded Wi-Fi credentials which are never reproduced in any project document, bundle or image. Both files are excluded from Git (`.gitignore` prepared; Git not initialized).

---

## 1. Product Architecture Overview

### 1.1 Product in one paragraph
Intuition Lab is a **pre-registered experiment laboratory plus a public evidence showcase**. In the private Laboratory the researcher records real GSR with an ESP32, runs RED/BLACK sessions under an enforced protocol (*the prediction is durably committed before the outcome exists*), trains and freezes a small explainable model, and analyzes the results. Through an explicit **Approved Research Export**, completed sessions are published as read-only data. The public **Showcase** lets anyone replay the recorded evidence (signal, prediction, commitment, recorded outcome, statistics) and run integrity checks, while stating plainly what such checks do and do not establish.

### 1.2 Environments
| | **Local Laboratory** (`lab`) | **Public Showcase** (`showcase`) |
|---|---|---|
| Where | Lenovo ThinkPad W540, Windows 10, native Python 3.12 / Node 22 | Existing Hetzner Linux VPS, one static container (or static directory) behind the existing edge |
| Runtime | FastAPI + SSE + SPA (lab build), SQLite research DB | **No application server.** Static SPA (showcase build) + published JSON bundles served by Nginx |
| Hardware | ESP32 over LAN | None |
| Random outcomes | Yes, after commit | **None; code absent** |
| Training/freeze | Yes | None; code absent |
| Writes | Research DB, artifacts, exports | **Nothing** (read-only filesystem, no volume) |
| Visitors | Operator/participant only | Judges/public, anonymous, no accounts, cookies or server state |
| Primary experience | Run real experiments | **Historical playback of authentic completed experiments** |

### 1.3 Four sections
| Section | Local Laboratory | Public Showcase (read-only) |
|---|---|---|
| **Laboratory** | Device connection, ESP32 self-test, diagnostics, operator-only viewer of captured windows, lab recordings | Recorded real GSR waveforms, acquisition parameters, quality-control results, device/acquisition metadata (generic; no addresses or identifiers). No device controls |
| **Experiment** | Session setup, protocol status, trial runner, fullscreen participant display, commit/seal/reveal; playback of local sessions | **Historical playback** of completed real experiments with original order, timestamps and results; pause/resume/step/scrub; never regenerates an outcome |
| **AI Studio** | Features, local training, model registry, freeze, per-prediction explanation, baseline comparison | Trained model versions, features, coefficients, per-trial explanations, training/validation results, baselines. No training or modification |
| **Research** | All local sessions, exploratory and confirmatory reports, interruption disclosure, integrity verification, export wizard | Hit rates, exact CIs, p-values (confirmatory only), power statement, limitations, interruption disclosure, Proof Panel, approved data downloads |

### 1.4 Operating modes (provenance is immutable per record)
| Mode | Provenance | Where | Purpose | Never |
|---|---|---|---|---|
| **Real Hardware** | `esp32` | `lab` | Authentic acquisition and experiments | — |
| **Simulation** | `simulated` | `lab`, tests, CI | Development, state-machine and failure-handling demonstration, technical verification | Presented as a physiological experiment; mixed with real data; contributing to Research statistics |
| **Replay / Playback** | original provenance preserved | `lab`, `showcase` | Read-only re-presentation of recorded data | Draws a new outcome, writes records, appears as a live experiment |

### 1.5 Primary journeys
- **Judge (Showcase):** About → pick an authentic experiment → watch the recorded signal and AI prediction → see the commitment → inspect the Proof Panel → reveal the recorded outcome → explore AI Studio, Research (statistics, interruptions, limitations) → download data → optionally follow the technical-verification instructions.
- **Developer/reviewer (clone & verify):** run the verification command (§6) → read the report with the SIMULATED banner → verify the published bundles offline.
- **Researcher (Lab):** hardware validation → protocol lock → early pilot → training → freeze → confirmatory → report → publish-check → export → approval → release.

### 1.6 Honest-presentation rules (both roles)
1. Persistent badges for provenance (`REAL · ESP32`, `SIMULATED`), phase, and in the Showcase **`HISTORICAL PLAYBACK`**.
2. "Expected under H0: 50%" next to every hit rate; the power statement next to every result.
3. Playback banner: *"Recorded on <date>. This is a replay of a completed experiment. No new random event is generated."*
4. **Two clocks** on every playback screen: *original record time* (UTC from the record, `seq`) and *playback time*.
5. Slow-motion of the commit→draw transition is labelled "not to scale" and shown next to the recorded latency.
6. Incomplete campaigns are labelled "incomplete; no confirmatory inference".
7. A wording catalogue (steering file) forbids "precognition detected" and similar claims.

### 1.7 Visual design direction (professional scientific)
Instrument-grade, restrained and legible: neutral graphite and paper themes (light/dark), a single cool accent, RED and BLACK encoded by **text label plus shape**, not color alone; self-hosted open-licensed typefaces (no CDN); design tokens shared by both builds; precise, minimal motion with a reduced-motion mode; waveform and timeline components as the visual signature (the "Evidence Tape", §9.2). Accessibility target WCAG 2.2 AA (verified by automated checks and manual review; no claim of full conformance without expert audit).

---

## 2. System Architecture

### 2.1 Context and trust zones

```mermaid
flowchart LR
  subgraph Z1["Zone 1 — Local Laboratory (private)"]
    ESP[ESP32 GSR device] -- "UDP 4210 / TCP 12345 (LAN Wi-Fi)" --> LAB["Lab app (FastAPI + SPA), 127.0.0.1"]
    LAB --> RDB[("research.db + artifacts")]
    LAB --> PC["publish-check / export"]
  end
  subgraph Z2["Zone 2 — Public GitHub repo + CI"]
    PC -- "approved bundle via reviewed PR" --> REPO["showcase-data/"]
    REPO --> CI["CI: bundle-verify, build-showcase, image"]
  end
  subgraph Z3["Zone 3 — Hetzner VPS (shared)"]
    CI -- "gated release" --> NGX["Nginx container: static SPA + data (read-only)"]
    EDGE["Existing edge proxy [VERIFY]"] --> NGX
  end
  V[Judge / public] -- HTTPS --> EDGE
```
One-way flow: **Lab → Repo → VPS**. No channel from the VPS to the Lab. The Lab is never exposed to the internet. The VPS holds no private data and no secrets that grant access to anything else.

### 2.2 Modular monolith (Lab) — packages and rules
```
backend/src/intuition_lab/
  core/        domain types, ports, state machine, canonical encoding, hashing, ids, clocks
  engine/      Experiment Engine: orchestrator, interruption/recovery handler, event log writer
  devices/     esp32/, simulated/            (implement core.ports.SignalSource)
  ai/
    features/  deterministic feature extraction (pure)
    inference/ frozen-model loader + predictor (pure)
    baselines/ deterministic baselines
    training/  scikit-learn training, validation, freeze   (lab only; dev dependency group)
  rng/         OutcomeGenerator (CSPRNG)
  storage/     research DB, migrations, repositories, backup
  research/    statistics, reports, power, interruption disclosure
  bundle/      bundle schema v1, allow-list export, publish-check, verifier, build-showcase (static site data builder)
  playback/    timeline builder (Python side, for build-time) 
  api/         FastAPI app factory (lab only), routers, SSE
  bootstrap/   composition root
  cli/         lab: backup, freeze, export, publish-check; dev/CI: build-showcase, verify-bundle, verify-demo
frontend/
  src/shared/      design system, waveform, timeline, proof panel, model explainer, stats views, playback engine (TS)
  src/lab/         device controls, trial runner, participant display, training UI, export wizard
  src/showcase/    catalog, read-only views, downloads
```
**Rules (enforced by automated tests):**
1. `engine` imports only `core`; devices, model, RNG and stores arrive through ports from `bootstrap`.
2. `ai.inference` and `ai.features` import only `core` + stdlib/numpy; never `rng`, `storage`, `engine`.
3. `rng` imports only `core` and `secrets`; it receives no prediction, window or model data.
4. **`engine.recovery` must not reference the `OutcomeGenerator` port.** A test injects a generator that fails the test if called, and runs every recovery scenario.
5. `playback` (Python and TypeScript) has no dependency on `rng` and uses no randomness (TS lint rule forbids `Math.random` and `crypto.getRandomValues` in `src/shared/playback/`).
6. `bundle` and `research` operate on data and do not import `engine`, `devices` or `rng`.
7. **Showcase guard:** the built showcase has no references to lab-only modules, makes no requests other than same-origin `GET` of static files under `/data/` and its own assets; container serves only `GET`/`HEAD`.

### 2.3 Ports
| Port | Responsibility | Implementations |
|---|---|---|
| `SignalSource` | acquire a raw capture | `Esp32Source`, `SimulatedSource` |
| `Predictor` | pure prediction from window + frozen model | `FrozenLinearModel` |
| `OutcomeGenerator` | draw an unpersisted outcome | `CsprngBinaryGenerator` |
| `Clock` | UTC, monotonic, run id | `SystemClock` (fake in tests) |
| `ResearchStore` | durable reads/writes | `SqliteResearchStore` |
| `ExperimentType` | outcome space and labels | `RedBlack` |
Only RED/BLACK, ESP32 + simulated sources and one model family are implemented; no plugin framework.

### 2.4 Runtime roles
| Aspect | `lab` | `showcase` |
|---|---|---|
| Delivery | `uvicorn` on `127.0.0.1` + Vite build (lab) | Static files: SPA (showcase build, hash routing) + `/data/…` |
| Python at runtime | Yes | **No** (Python only builds the data in CI/dev) |
| Database | research DB (`kind=research`), read/write | none at runtime; JSON bundles verified by SHA-256 against manifests |
| Capabilities | device control, run trials, train/freeze, export, playback | playback, read-only views, downloads |
| Config | env + `.env.local` | none (static) |
Roles are enforced by **absence of code** in the showcase artifact, and by `lab` refusing to open any DB whose `meta.db_kind` ≠ `research`.

### 2.5 Lab process model
One API process/worker; one asyncio task per active session; one DB writer lock; `DeviceLease` (Laboratory *or* Experiment owns the ESP32); server timers authoritative; SSE with `seq` and `Last-Event-ID` for live trial status.

### 2.6 Technology (proposed, partly approved)
| Area | Choice |
|---|---|
| Lab backend | Python 3.12, FastAPI, Pydantic v2, stdlib `sqlite3` with explicit SQL |
| ML | scikit-learn for training (dev/lab only); **inference from JSON model artifacts without sklearn** (lab and build tooling) |
| Frontend | Vue 3, Vite, TypeScript, Pinia, Vue Router (hash history), canvas charting (uPlot-class) |
| Showcase hosting | `nginx-unprivileged` container, static files |
| Tests | pytest + Hypothesis; Vitest (+ fast-check); Playwright smoke (Plus) |
| Quality | ruff, mypy/pyright, eslint, vue-tsc |
| License | **MIT** |

---

## 3. Experiment Lifecycle (Lab)

### 3.1 States

```mermaid
stateDiagram-v2
  [*] --> CREATED
  CREATED --> CAPTURING: start (after ITI)
  CAPTURING --> CAPTURED: payload stored
  CAPTURING --> VOID_PRE_COMMIT: device error / timeout
  CAPTURED --> PREDICTED: QC pass, features, frozen model
  CAPTURED --> VOID_PRE_COMMIT: QC fail
  PREDICTED --> COMMITTED: durable commit
  COMMITTED --> OUTCOME_GENERATED: draw immediately, durable store
  COMMITTED --> INTERRUPTED_POST_COMMIT: failure or crash before outcome is durable
  OUTCOME_GENERATED --> REVEALED: reveal transaction
  REVEALED --> [*]
  VOID_PRE_COMMIT --> [*]
  INTERRUPTED_POST_COMMIT --> [*]
```
- `VOID_PRE_COMMIT` (reasons: `qc_failed`, `device_error`, `timeout`, `crash`) is reachable only before `COMMITTED`.
- `OUTCOME_GENERATED` is entered **only after the outcome row is durably stored**.
- `REVEALED` may carry `recovered_reveal = true` (reveal completed after a restart).
- Every non-success terminal state is recorded, counted and published; none is deleted or hidden.

### 3.2 Sequence

```mermaid
sequenceDiagram
  participant UI as Participant UI
  participant E as Experiment Engine
  participant S as SignalSource
  participant P as Predictor (pure)
  participant DB as Research store
  participant R as OutcomeGenerator
  UI->>E: start trial
  E->>DB: TRIAL_CREATED
  E->>S: acquire 6 s window
  S-->>E: RawCapture
  E->>DB: payload + QC (CAPTURED)
  E->>P: PredictorInput(window, frozen model)
  P-->>E: Prediction
  E->>DB: COMMIT row + event (durable)
  DB-->>E: commit returned
  E->>R: draw() immediately
  R-->>E: bit (memory only)
  E->>DB: OUTCOME row + event (durable)
  E-->>UI: OUTCOME sealed (no value)
  UI->>E: reveal
  E->>DB: tx REVEALED + hit/miss
  E-->>UI: outcome + hit/miss
```

### 3.3 Timing (provisional; locked after hardware validation)
| Step | Duration |
|---|---|
| ITI (reveal → next capture) | ≥ 10 s (provisional) |
| Capture window | 6 s = 2 s baseline + 4 s analysis (provisional) |
| Download + parse + QC | ≈ 1 s (to be measured) |
| Features + inference | < 100 ms |
| Commit → draw → outcome durable | **immediate; milliseconds; measured and recorded** |
| Reveal presentation | ≈ 2 s (UI) |
| **Trial total** | ≈ 19–22 s, so 200 trials ≈ 65–75 min of active time plus settling |
Recorded per trial: `t_capture_end`, `t_commit_durable`, `t_draw`, `t_outcome_durable`, `t_reveal`, each with `seq`, UTC and same-run monotonic time; latencies computed only from same-run monotonic values.

### 3.4 Commit protocol
- Commit record fields: trial/session ids, `seq`, label, integer fixed-point score, SHA-256 of raw payload, feature vector, model artifact and protocol file, 128-bit salt, run id, UTC, mono time. **Hashed records contain only integers and strings (no floating point)** so hashes are identical in Python and TypeScript. P(RED) is derived for display.
- `commit_hash = SHA-256(canonical_encoding(record))`; shown to the participant at `COMMITTED`.
- The engine calls the REG **immediately** after the commit transaction returns. No deliberate delay exists anywhere between commitment and draw.

### 3.5 Interruption and recovery policy
Principle: **recovery never draws, redraws or substitutes an outcome.** A failure is a recorded event, not something to be smoothed over.

| # | Failure point | What the record contains | Recovery action | Terminal status | Primary analysis | Disclosure |
|---|---|---|---|---|---|---|
| 1 | Before commit (capturing, captured, predicted) | no commitment | none; mark | `VOID_PRE_COMMIT` (`crash`) | not included (no prediction committed) | counted and listed in void statistics |
| 2 | After commit, before the draw started | commitment, no outcome | **no RNG call**; mark | `INTERRUPTED_POST_COMMIT` | not included (no outcome exists) | committed prediction published; counted; sensitivity bounds |
| 3 | During draw or durable persistence | commitment, no outcome row | identical to 2; **2 and 3 cannot be distinguished from the record and the policy is the same by design**; a draw may have occurred in memory and was never stored, shown or logged | `INTERRUPTED_POST_COMMIT` | not included | as 2, with the note that a discarded draw may have existed |
| 4 | After outcome durable, before reveal | commitment and outcome | complete the reveal on restart | `REVEALED`, `recovered_reveal = true` | **included** | flagged; a sensitivity analysis excludes flagged trials |
(Reveal is a single atomic transaction: after a crash it either committed — status `REVEALED` — or did not — case 4.)
- Any post-commit failure that is not a crash (database error, generator error) takes the same path as 2/3.
- Why exclusion of 2/3 is defensible: no outcome was ever observed by anyone, so excluding them cannot depend on the outcome. It is still always disclosed, with their predictions and **worst-case sensitivity bounds** (all-hit / all-miss).
- Confirmatory phase length is defined as **N revealed trials**, with a preregistered **maximum number of attempts** and an **interruption-rate flag threshold**; exceeding the threshold labels the campaign "compromised by interruptions" in every report (values: decision D-5).
- **The recovery and exclusion policy lives in the protocol file and is locked (hashed, committed to the repository) before the first confirmatory trial**; it cannot be changed afterwards without invalidating the confirmatory phase.
- Durability: SQLite WAL with `synchronous=FULL` for commit/outcome/reveal transactions; backups through the SQLite backup API.
- Tests: crash injection at every step boundary (process kill and raised exceptions), asserting the table above, and that the generator is never called during recovery.

### 3.6 Outcome confidentiality (live trials)
No response schema for non-revealed trials contains an outcome field (REST or SSE); the reveal transaction is the only output path; logs use allow-listed fields; statistics and exports include only revealed trials; a test iterates all states × all routes. Scope: application interfaces, not direct file access.
In the **Showcase**, bundles contain completed trials including outcomes (all are historical). The playback UI hides the outcome until the original reveal point as a **presentation choice, not a security property**; the data are downloadable.

### 3.7 Time and ordering
Order is by DB `seq`. UTC is informational. Monotonic values are stored with the process **run id** and compared only within one run; cross-run durations are null and flagged. Playback displays the recorded UTC and `seq` and never recomputes times.

### 3.8 Historical playback

```mermaid
stateDiagram-v2
  [*] --> LOADED: trial JSON fetched and hash-checked
  LOADED --> PLAYING: play
  PLAYING --> PAUSED: pause
  PAUSED --> PLAYING: resume
  PAUSED --> PAUSED: step / scrub / speed
  PLAYING --> REVEAL_GATE: playhead reaches recorded outcome event
  REVEAL_GATE --> REVEALED_HISTORICAL: user presses "Show recorded outcome"
  REVEALED_HISTORICAL --> COMPLETE
  COMPLETE --> LOADED: restart
```
Playback is a pure function `(timeline, playhead, speed) → view state`. The commit→draw transition (milliseconds in the record) may be shown in slow motion marked "not to scale", next to the recorded values. Wording at the gate: *"Recorded outcome (drawn at <original time>, seq N). It is being shown, not generated."* Skipping the ITI is labelled as skipping.

---

## 4. Data Architecture

### 4.1 Stores
| Store | Contents | Lives in |
|---|---|---|
| **Research DB** (`kind=research`) | Sessions, trials, events, windows (BLOBs), commitments, outcomes, reveals, models, analysis runs, publications | Laptop only; backed up locally |
| **Lab artifacts** | Frozen model JSON, lab recordings, generated bundles | `data/` (git-ignored) |
| **Approved bundles** | Immutable Approved Research Exports | `showcase-data/<bundle_id>/` in the public repo after approval |
| **Showcase data** | Static JSON derived from bundles at build time + verbatim payload files | Inside the Showcase image under `/data/` |
Trial windows are BLOBs in SQLite so capture and commit are atomic; recordings and bundles are files with SHA-256 manifests.

### 4.2 Core entities (logical)
```
protocols(id, version, json, sha256, locked_at_seq, locked_wall_utc, hardware_validated)
models(id, family, version, status[candidate|frozen], artifact_path, sha256, trained_on_session_ids, frozen_at_seq, metrics_json)
sessions(id, kind[experiment|lab_recording|engineering], phase[training|confirmatory|validation|demo],
         provenance[esp32|simulated], protocol_id, model_id NULL, started_seq, closed_seq, run_id, participant_pseudonym)
trials(id, session_id, index, state, void_reason NULL, interruption_reason NULL, recovered_reveal, created_seq)
events(seq PK AUTOINCREMENT, trial_id NULL, session_id, type, wall_utc, mono_ns, run_id, payload_json_without_outcome)
captures(trial_id PK, payload BLOB, payload_sha256, n_samples, qc_json, effective_rate, source_meta_json)
features(trial_id PK, vector_json, sha256)
predictions(trial_id PK, label, score_fixed, model_id)
commitments(trial_id PK, seq, commit_hash, salt, record_json, wall_utc, mono_ns, run_id)
outcomes(trial_id PK UNIQUE, seq, value, t_draw_mono_ns, wall_utc, run_id)   -- trigger: needs earlier commitment
reveals(trial_id PK, seq, hit, wall_utc)
chain(seq PK, record_hash, prev_hash)
analysis_runs(id, scope, params_json, result_json, created_seq)
publications(id, bundle_id, bundle_sha256, session_ids, approved_by, approved_utc, consent_ref_sha256, checks_json)
meta(key, value)                                     -- schema_version, db_kind
```

### 4.3 Dataset roles
Immutable `phase` per session. Training reads only revealed `training` trials from closed sessions; the freeze records `frozen_at_seq`; a confirmatory session requires a locked protocol and a frozen model. The confirmatory analysis reads only `phase=confirmatory AND provenance=esp32` of one protocol. Hardware-validation recordings never enter training or confirmatory analysis.

### 4.4 Separation of real, replay and simulated data
- `provenance` NOT NULL with `CHECK`; `confirmatory ⇒ esp32`; child tables carry `provenance` enforced equal to the session by trigger.
- Bundle manifests declare `provenance` per session. Research queries hard-filter `esp32`. Simulated content lives under the `engineering` namespace and has no hit-rate statistics.
- Replay is not stored data; it is a view over bundles and keeps the original provenance.
- Exports and reports refuse mixed-provenance input; the showcase build fails on violations (e.g., a `simulated` session in the real set, or a development fixture in a release build).
- UI: provenance chip on every list row and header; the Engineering area uses a distinct, unmistakable treatment.

### 4.5 Approved Research Export (bundle v1)
```
showcase-data/<bundle_id>/
  manifest.json     bundle_id, schema_version, created_utc, software commit, sessions[], protocol_sha256,
                    model_sha256[], chain_heads[], counts (revealed, void, interrupted, recovered),
                    file hashes, approval {approved_by, approved_utc, scope}, consent_ref_sha256,
                    data_license, limitations_text, supersedes
  protocol.json  models/*.json  sessions.jsonl  trials.jsonl  events.jsonl  chain.json
  captures/*  (verbatim payloads + parsed samples)   features.jsonl  predictions.jsonl
  commitments.jsonl  outcomes.jsonl  reveals.jsonl   analysis/report.json   recordings/*
```
- **Allow-list serialization:** device identifiers, addresses, host names, local paths, free-text notes and participant names do not exist in the schema.
- **Whole closed sessions only**, with every trial (including void, interrupted and recovered ones). Selective inclusion of trials is impossible.
- Original UTC timestamps and `seq` preserved (needed for playback).
- **Immutable:** corrections are new bundles with `supersedes`; superseded bundles remain visible as such.
- Floats do not appear in hashed records (integers and strings only).

### 4.6 Pseudonymization and consent
Pseudonyms only (`P-01`); mapping stays in the lab. A consent reference hash per participant is in the manifest; publishing waveforms requires consent from every participant in the bundle. For the MVP the proposal is: participants = project owner (and team members who consent). GSR waveforms are treated as personal data; the Showcase privacy note states what is published and how removal works (superseding bundle + redeploy).

### 4.7 Reports at any N
- **Exploratory report:** available for any phase and any N ≥ 1; descriptive counts, exact CI, baselines, interruptions; labelled "exploratory; not pre-specified; no inferential claim".
- **Confirmatory report:** the frozen model on `confirmatory` sessions with the locked N; two-sided exact binomial, α = 0.05. If fewer than N revealed trials exist: **"INCOMPLETE — no confirmatory inference"**, with descriptive counts and CI only and no p-value or conclusion (decision D-6).

---

## 5. Evidence Model and Proof Panel

The platform shows what its **recorded execution sequence** says. It does not independently prove that a physical experiment happened as recorded. The Proof Panel presents five clearly separated categories.

| # | Category | What the Showcase shows | How | What it does **not** establish |
|---|---|---|---|---|
| 1 | **Consistency of recorded events** | "According to the record, the prediction was committed at seq N, and the outcome was generated at seq N+1, x ms later." State-machine validity, monotonic `seq`, same-run monotonic times, row relations | Computed from the bundle, in the browser and at build time | That the events occurred as recorded |
| 2 | **Detection of modifications** | Record hashes, commit hash, hash chain and manifest file hashes recompute correctly | WebCrypto in the browser (commit hash, payload hash, chain, manifest); Python verifier in CI and offline | Anything about an operator who rewrote the entire bundle and chain. A head is a meaningful reference only if it was obtained independently of the bundle |
| 3 | **Reproducibility of calculations** | Prediction re-run from the published window and model; statistics recomputed | Build-time Python verification (published as a build report), offline CLI, in-browser score-from-features (Core) and in-browser statistics and feature extraction (Plus) | That the input window came from a real sensor |
| 4 | **Independent evidence, where available** | Third-party-recorded publication times of hashes (e.g., GitHub push or release, the competition submission) bound when a hash existed; hardware video | Links; stated limits | **Not** the order of events inside a trial; **not** that the experiment ran; Git author dates are not independent evidence. None of this is required by the MVP |
| 5 | **Limitations of operator-controlled evidence** | A fixed panel: the operator controls the hardware, software, database, bundle and publication; remote viewers cannot verify physical acquisition | Static text, always visible | — |

Rules: the panel must never display a single "verified" badge; each category shows its own status and its own limit. Publishing the protocol-lock hash and the model-freeze hash at their creation is recommended practice (it helps category 4 in a narrow sense) and is described as a publication record, not as proof.

---

## 6. Independent Technical Verification Workflow

Goal: anyone who clones the repository can, **without hardware, accounts or network**, verify the engineering claims, and can distinguish this verification from a physiological experiment.

### 6.1 Commands (Windows PowerShell and Linux shell; Python 3.12 only; Node optional)
| Command | What it does |
|---|---|
| `scripts/verify` (`.ps1` / `.sh`) | Creates a venv with pinned dependencies, then runs the three steps below and prints a summary table with check ids traceable to requirements |
| `pytest` | Unit, integration and property-based tests |
| `intuition-lab verify-demo` | Runs a complete **simulated** end-to-end session in a temporary directory (training → freeze → confirmatory, with injected faults and crash scenarios), exports a bundle, verifies it, writes `technical-verification-report.html/json` |
| `intuition-lab verify-bundle showcase-data/<id>` | Verifies the published (real) bundles offline: hashes, chain, ordering, prediction re-run, statistics recomputation, provenance rules |

### 6.2 What it demonstrates
| Claim | Evidence in the verification |
|---|---|
| Trial state machine is correct | Property-based tests over arbitrary command sequences and fault schedules: only legal transitions occur; terminal states are final; every trial ends in exactly one terminal state |
| Prediction is committed before outcome generation | Database-level rejection of an outcome without an earlier commitment (adversarial insert attempt); `seq` ordering checked on every trial in the simulated session; ordering checked on published bundles |
| Predictor cannot access future outcomes | Import-boundary test; instrumented store that fails on any outcome read during prediction; a deliberately "leaky" predictor test double is rejected; predictions identical when the outcome table is poisoned |
| Random events are independent of predictions | The generator receives no prediction/window/model (signature test); mocked bit source proves exact mapping; statistical canaries (frequency, runs, dependence between predictions and outcomes) on a large number of simulated draws, **with their limited power stated** |
| Recovery never fabricates outcomes | Crash-injection suite for the four cases in §3.5; a generator that fails if called in recovery |
| Results are calculated correctly | Hit/miss rules; exact binomial p-values against independent reference values; CI coverage by Monte-Carlo; report recomputed from raw records equals the stored report |
| Real, replay and simulated data are separated | Database `CHECK`/trigger tests; bundle builder and report refusing mixed provenance; verification of published bundles reports their provenance |

### 6.3 Presentation
The report begins with: **"TECHNICAL VERIFICATION — SIMULATED DATA — NOT A PHYSIOLOGICAL EXPERIMENT."** No hit-rate significance is displayed for simulated data; only protocol behavior. CI runs the same workflow on Windows and Linux and attaches the report to the run (Plus: a snapshot is linked from the Showcase's "How to verify" page). The public website remains a historical showcase and never generates experiments.

---

## 7. Local and Production Infrastructure

### 7.1 Local Laboratory (Windows 10, native)
- Layout: `C:\f\proj\kiro\hak\{backend,frontend,infrastructure,tests,docs,showcase-data,scripts,.kiro,.github}`; untracked: `_reference`, `data`, `.env.local`.
- `uvicorn` in `lab` role on `127.0.0.1`; Vite dev server proxy; participant display = second browser window (fullscreen) on the same host. The Showcase can be previewed locally from the same static build; this is also the **offline fallback**.
- Config: Pydantic settings from environment + git-ignored `.env.local`; committed `.env.example` with placeholders; ESP32 address only in local config.
- **Backups:** nightly SQLite-API backup of the research DB to a second location (the owner's choice, D-8), periodic restore test, bundles as secondary copies.
- Cross-platform: `pathlib`, UTF-8, no OS-specific code outside scripts; CI on `windows-latest` and `ubuntu-latest`.

### 7.2 Showcase: static versus API (evaluation)
| Criterion | **Option 1: static Vue + JSON bundles + Nginx** | **Option 2: Vue + read-only FastAPI** |
|---|---|---|
| Security surface | Static file server only; GET/HEAD; no application code or runtime to exploit; strict CSP | Adds a Python runtime, dependencies and endpoints to patch and rate-limit |
| Complexity | A build step (Python builds JSON in CI); one tiny container | Two containers, health checks, DB handling, API contract |
| Resources on shared VPS | Roughly tens of MB RAM, negligible CPU (not yet measured) | Python process ≈ 100–250 MB RAM plus CPU for on-demand work (estimate, unmeasured) |
| Maintenance | Rebuild on data change; nginx image updates | Dependency updates, security patches, runtime errors |
| Dataset verification | Hash-check each fetched file against the manifest; WebCrypto for commit hash/chain; build-time Python verification report; offline CLI | Server can run the same Python verifier on demand, but trust is shifted to the server |
| Playback | Fully supported client-side from per-trial JSON | Same; server adds no capability needed here |
| Extensibility | New server-side features require adding an API later (bundle format unchanged) | Easier for future dynamic features |
| Availability through Jan 29, 2027 | Trivial to keep alive; **portable** to any static host (e.g., a GitHub Pages mirror) | Needs the runtime alive and patched for ~8 weeks |
| Rollback | Redeploy previous image/dir | Same plus API/DB compatibility |
| Fit to the competition showcase | Fully sufficient (interactive playback, stats, downloads, proofs) | No additional benefit for the required scope |

**Recommendation: Option 1 (static).** The required showcase needs no server-side computation: statistics, verification reports and downsampled waveforms are precomputed at build time by the same Python code the Lab uses, and the browser performs hash/chain/score checks. If a future feature needs a server, a read-only API can be added later without changing the bundle format. FastAPI stays in the Lab only.

### 7.3 Hosting options for the static Showcase on the VPS
| Option | Description | Verdict |
|---|---|---|
| **1a** | One `nginx-unprivileged` container (Compose project `intuition-lab`) bound to `127.0.0.1:<port>`, existing edge proxies a hostname to it. Image = SPA + data | **Recommended**: isolation, immutable releases, easy rollback |
| 1b | Static directory served by a server block in the existing Nginx; deploy by file sync and symlink swap | Fewest resources but couples to the shared proxy config; fallback if Docker is unsuitable |
| 1c | Free static mirror on GitHub Pages (same build, hash routing) | Optional availability insurance for the judging period; no extra server |
Hash-based routing makes the SPA host-agnostic (no rewrite rules).

### 7.4 VPS information still requiring inspection [VERIFY]
1. OS, kernel, uptime, NTP, unattended-upgrade/reboot policy, **Docker enabled at boot**.
2. CPU cores, RAM, swap, disk, current load from Museum Puzzles.
3. Docker Engine/Compose versions; existing projects, networks, ports and volumes; default log driver/rotation.
4. What owns ports 80/443 (host Nginx, Traefik, Caddy, other); config layout; certificate method and renewal; wildcard availability.
5. DNS: who controls the zone; hostname for the Showcase; IPv6; CAA; **domain registration and VPS contract valid beyond Feb 2027**.
6. Firewall (ufw/iptables/Hetzner), SSH policy, deploy user and sudo rules.
7. Registry reachability for image pulls; outbound restrictions.
8. Existing monitoring/backup; where an uptime check could run.
9. Legal notices/privacy requirements for the hostname and jurisdiction.

### 7.5 Isolation from Museum Puzzles
Own Compose project name; own network; unique container name; no host ports 80/443; published only on `127.0.0.1:<high port>`; `mem_limit` ≈ 64 MB, `cpus` ≈ 0.25, `pids_limit`; read-only root filesystem; no volumes; non-root; `cap_drop: ALL`; `no-new-privileges`; one added vhost/route at the edge validated with `nginx -t` and reloaded (never restarted); own directory and deploy user.

### 7.6 Security boundaries
| Boundary | Rule |
|---|---|
| Internet ↔ Showcase | HTTPS via edge; `GET`/`HEAD` only (405 otherwise); no cookies, accounts, uploads or forms; CSP `default-src 'self'`, `connect-src 'self'`, `frame-ancestors 'none'`; HSTS for this host only |
| Showcase ↔ Lab | **None.** No network path, no shared secrets, no pull of unpublished data |
| Showcase content | Only approved bundles; manifest hashes verified in CI and by the browser |
| Lab ↔ network | ESP32 on LAN only; Lab bound to localhost |
| Repository | Approved data only under `showcase-data/` with CODEOWNERS review; deny-string scanning; forbidden-path checks |
| Admin | No admin HTTP surface exists anywhere on the VPS; operations via SSH and the deploy script |
Abuse protection is minimal by design (no writes, no sessions): `limit_req`/`limit_conn` at Nginx with **generous limits that do not impede judges** ("without restriction" — no login, geo-blocking or quotas), immutable cache headers, bounded log retention. Growth surfaces: logs only.

---

## 8. Deployment Architecture

### 8.1 Topology
```mermaid
flowchart TB
  V[Visitor] -->|"HTTPS 443"| EDGE["Existing edge proxy (owns 80/443) [VERIFY]"]
  EDGE -->|"127.0.0.1:18xxx"| NGX
  subgraph Compose["Compose project: intuition-lab (single service, no volumes)"]
    NGX["nginx-unprivileged: SPA + /data (read-only rootfs)"]
  end
```
(Dockerfile and Compose are written during implementation.)

### 8.2 Release artifact
`build-showcase` (Python, CI) = verify bundles → produce `dist/` (SPA + `/data/…`) → build image `intuition-lab-showcase:<tag>` → push to a registry (image holds no secrets) → release notes list the image digest, bundle ids and hashes. The image digest therefore identifies exactly which data are public.

### 8.3 CI (GitHub Actions)
| Stage | Trigger | Content |
|---|---|---|
| verify | push/PR | forbidden-path + secret scan, ruff, mypy/pyright, `pytest` on Windows + Linux, eslint, vue-tsc, Vitest |
| technical-verification | push/PR | `verify-demo` and report as artifact (Windows + Linux) |
| bundle-verify | PR touching `showcase-data/` | schema, allow-list, hashes, chain, completeness, deny-strings (CI secret list), recomputation of statistics, provenance rules, no fixtures |
| showcase-guard | every build | no lab-only code in `dist/`; same-origin GET-only requests; CSP present; container serves only GET/HEAD |
| build | `main` and tags | build showcase image; scan |
| smoke | after build | start the container in CI: pages, data files, `POST` → 405, headers, hash-check of a data file |
| release | tag `vX.Y.Z` | GitHub release, changelog, digests |

### 8.4 Controlled deployment and rollback
- No automatic production deploy on ordinary pushes. Deploy only from a tagged release via `workflow_dispatch` with a protected `production` environment (required reviewer), or manually by the owner running the same script (decision D-4).
- `deploy.sh <tag>`: pull by digest → `compose up -d` → smoke checks → automatic rollback to the previous digest on failure; `releases/current` and `releases/previous` recorded.
- Because the Showcase is stateless, rollback = redeploy the previous digest; no data migration or restore.

### 8.5 Backups
| Asset | Strategy |
|---|---|
| Showcase | Nothing to back up (Git + registry are the source of truth) |
| **Research DB** | Nightly backup on the laptop to a second location + periodic restore test |
| Models/recordings | Included in the research backup; frozen models are also in bundles |

### 8.6 Availability through the judging period
Required: free, unrestricted access **until Jan 29, 2027 1:00 pm PT** (re-verify). Plan: tag a release freeze (`v1.0.0`) at submission; after Dec 4 only critical availability fixes; external uptime check; TLS-expiry and domain-renewal reminders; VPS contract confirmed through at least Feb 28, 2027; optional static mirror (1c); the repository README states the permanent URLs; no changes that alter the submitted behavior.

### 8.7 Observability
Nginx access/error logs with rotation and short retention; `/healthz` static file; Lab structured JSON logs with allow-listed fields (no outcome values before reveal).

---

## 9. Competition Demo Architecture

### 9.1 Configurations
| Config | Where | Purpose |
|---|---|---|
| **A. Public Showcase** (primary) | VPS, HTTPS | What judges use; no hardware needed |
| **B. Hardware evidence** | Video (and live if feasible) | The real rig recording a trial — the only link between judges and the instrument |
| **C. Offline fallback** | Laptop, static Showcase build from the same bundles, no network | Works without internet or VPS; source for the recorded demo |
| **D. Clone & verify** | Anyone's machine | Technical verification (§6) |

### 9.2 The Evidence Tape (defining visual)
A scrubbable view per trial with three tracks rendered **from records**:
1. **Signal:** recorded 6 s waveform (baseline vs analysis segment shaded).
2. **Protocol events:** window captured → prediction → **commitment (hash, seq)** → outcome generated (seq, latency) → revealed, each with original UTC.
3. **Proof:** the five Proof Panel categories (§5), collapsed to a summary with expandable detail.
Slow-motion of the commit→draw step is shown with the recorded latency beside it and the "not to scale" label.

### 9.3 Three-minute script (target < 3:00)
| Time | Content |
|---|---|
| 0:00–0:20 | The question; honest premise: "you cannot wear our sensor, so you see recorded evidence you can audit" |
| 0:20–1:20 | Experiment: pick a real trial → waveform → AI prediction → commitment → ordering → show recorded outcome |
| 1:20–1:50 | AI Studio: features, simple frozen model, baselines |
| 1:50–2:20 | Research: campaign result with CI, power statement, interruptions and limitations |
| 2:20–2:40 | Laboratory + hardware footage; mention of `verify` workflow |
| 2:40–3:00 | Built with Kiro: specs, steering, hooks, property-based tests |
Results shown are only real ones; if the campaign is incomplete, the page says so.

### 9.4 Competition compliance checklist (from §0.2)
| Rule | Architecture response |
|---|---|
| Free, unrestricted access until judging ends | Static Showcase, no login, no quotas, kept alive through Jan 29, 2027 (§8.6) |
| Public GitHub repo, license | MIT; license file at root |
| `/.kiro` at root, not ignored | Repo root = `C:\f\proj\kiro\hak`; `.gitignore` deliberately omits `.kiro` |
| Instructions to run | README: Showcase local preview; `scripts/verify`; Lab setup for hardware owners |
| Pre-existing work disclosed | README + submission: ESP32 firmware and the earlier Python logger pre-date the submission period (filename pattern suggests an earlier date — owner to confirm); not copied; hardware protocol re-implemented. Decision D-9 on publishing a sanitized firmware copy |
| Hardware access may be requested | Documented hardware description; owner to decide if a device could be provided on request (risk R-4) |
| Video < 3 min, YouTube, footage of the project functioning | §9.3; hardware footage; royalty-free or no music |
| Kiro write-up | Maintain `docs/KIRO_USAGE.md` continuously (specs, steering, hooks, PBT, custom agents, MCP if any) |
| Category | Proposed **Frankenstein** (hardware + embedded firmware + ML + CSPRNG + commitment protocol + web, stitched together). The professional design deliberately forgoes Costume Contest; Stage One theme fit is a risk to review (R-5) |
| Third-party licenses/data | Dependency and font license check in CI; dataset license decision |
| Eligibility (rules §3) | Owner to verify |

---

## 10. Implementation Roadmap (Nov 7 → Dec 4, 2026)

**Critical path:** working experimental engine → ESP32 integration → authentic measurements → frozen-model evaluation → approved publication → polished Showcase. Hardware integration is **not** postponed; the first minimal real experiment happens in week 2.

| Milestone | Dates | Deliverables | Exit criteria |
|---|---|---|---|
| **M0 Decide** | Nov 7–9 | Owner review; decisions in §12; `.gitignore` review; VPS inspection; hostname; consent plan | Requirements v0.3 approved |
| **M1 Spec + skeleton** | Nov 10–12 | `design.md`, `tasks.md`; steering + hooks; **then** `git init` (with approval); repo skeleton, MIT license; CI verify; bundle schema v1; **static Showcase skeleton deployed to the VPS with a DEV FIXTURE banner** | Infra risk retired; showcase-guard works |
| **M2 Engine** | Nov 12–16 | State machine, research DB + triggers, commit/REG/reveal, interruption policy, simulated source, recovery tests, minimal participant UI, `verify-demo` v1 | Simulated end-to-end session + crash scenarios green on Windows + Linux |
| **M3 First real experiment** | Nov 15–19 | ESP32 adapter (fixtures + hardware), nonce/QC, hardware validation recordings, **first real minimal session (≈ 20 trials, exploratory)**, exploratory report, first real bundle | Authentic bundle exists |
| **M4 AI + publication + playback v1** | Nov 18–24 | Features, linear model (JSON), registry/freeze, baselines, statistics, publish-check/export, `build-showcase`, playback v1 on the first real bundle | Real data playable in the static Showcase |
| **Gate** | Nov 25 | Protocol lock (including recovery/exclusion policy), hash committed to the public repo | Campaign may start |
| **M5 Campaign + polish (parallel)** | Nov 25–Dec 1 | Training (100) → freeze → confirmatory (100); chain heads/protocol hashes published; Showcase UI polish (Evidence Tape, Proof Panel, AI Studio, Research, Laboratory); hardware video footage | Honest campaign data; demo script runs |
| **M6 Release** | Dec 1–3 | Final publish-check and approval; PR; bundle-verify; gated release; rollback rehearsal; README, `KIRO_USAGE.md`, limitations; video upload; submission form | Showcase live; verification passes; submission ready by Dec 3 evening |
| **Submit** | **by Dec 4, 14:00 PT (22:00 UTC)**; internal target Dec 3 | Submission | — |
| **Judging** | Dec 16 – Jan 29 | Release freeze; availability monitoring | URL stays up |
Administrative: if Kiro credits are wanted, the credit request is due Dec 1, 12:00 PT (per rules).

**Contingencies:** if the confirmatory campaign is incomplete by Dec 1, publish completed sessions with their phases and mark the confirmatory section "INCOMPLETE — no confirmatory inference". Reducing N is allowed only by a documented amendment before confirmatory data collection.
**Cut line (in order):** Stretch → Plus (Engineering bundles, Pages mirror, in-browser statistics and feature re-run, Playwright) → fake-ESP32 server → advanced diagnostics. **Never cut:** ordering, confidentiality and interruption handling in the Lab; frozen-model evaluation; publish-check and bundle-verify; showcase guard; honest statistics and limitations; playback labelling; secrets checks; the technical verification workflow.

---

## 11. Alignment with `requirements.md`

`requirements.md` v0.3 has been rewritten to match this document. Mapping from v0.2:
| v0.2 | v0.3 |
|---|---|
| Req 1 ordering | R2 (new terminal states, immediate draw) |
| Req 2 confidentiality | R3 (scoped to live Lab trials; playback concealment is presentation only) |
| Req 3 durability/recovery | R4 (interruption policy; recovery never draws), R20 (integrity) |
| Req 4 time | R5 (latency fields; no hold) |
| Req 5 RNG | R6 |
| Req 6–8 ESP32/nonce/window | R7–R9 |
| Req 9 simulation/demo | R10 (dev/test/verification only); public visitor execution removed; R21–R25 Showcase; R26 verification workflow |
| Req 10–14 model/training/stats/baselines/carryover | R11–R15 (plus exploratory vs confirmatory reports at any N) |
| Req 15 UI | R16 (Lab sections), R24 (Showcase sections), R35 (design) |
| Req 16 tests | R26 |
| Req 17 Kiro | R34 |
| Req 18 hardware validation | R36 |
| Req 19 secrets | R33 |
| Req 20 platform/export | R28, R17–R19 (publication) |
| — | New: R1 roles, R22 playback, R23 Proof Panel, R27 competition compliance, R29–R32 deployment/CI/availability/backups, R37 early real experiment |

### 11.1 Remaining contradictions or tensions (not resolved silently)
1. **Theme fit vs professional design:** Stage One asks for reasonable fit with the hackathon theme; the owner chose a non-Halloween design. Mitigation: Frankenstein category narrative. Residual risk: R-5.
2. **"Newly created" vs reference code:** the firmware and logger pre-date the submission period (suspected from filename; unconfirmed). Disclosure is planned; whether a sanitized firmware copy is published is open (D-9).
3. **Hardware not widely available vs hardware access clause:** the sponsor may request physical access (R-4).
4. **Static Showcase vs "read-only API" wording** in earlier discussions: resolved in favor of static; `showcase` is no longer a Python runtime role.
5. **Raw data as files vs BLOBs:** resolved as BLOBs in the research DB; bundles/recordings are files.
6. **Verification of authenticity:** the platform cannot prove physical authenticity to remote viewers; §5 says so explicitly.

---

## 12. Decisions, Assumptions and Risks

### 12.1 Finalized decisions (this baseline)
Modular monolith · two roles `lab`/`showcase` · Showcase = static site, no Python at runtime · FastAPI for Lab only · SQLite research DB with BLOB windows · JSON frozen models, inference without sklearn · real experiments only in the Lab · authentic historical playback as the primary Showcase experience · read-only approved bundles · allow-list export, whole closed sessions only · immediate draw after durable commit · recovery never draws · interruption disclosure and policy locked before confirmatory · five-category Proof Panel · independent technical verification workflow · MIT license · professional scientific design · Kiro specs/steering/hooks/PBT · no mandatory MCP · separate isolated deployment on the VPS · firmware unchanged.

### 12.2 Open decisions
| ID | Decision | Proposal |
|---|---|---|
| D-1 | Hostname/subdomain and DNS control | Dedicated subdomain [VERIFY] |
| D-2 | Hosting variant | 1a container; 1b fallback; 1c Pages mirror as optional insurance |
| D-3 | Edge integration with the existing proxy | Edge terminates TLS and forwards to `127.0.0.1:<port>` |
| D-4 | CD path | Tagged release + gated `workflow_dispatch`, or fully manual |
| D-5 | Interruption parameters | Max attempts; interruption-rate flag threshold (values to be set in the protocol before confirmatory) |
| D-6 | Reporting of incomplete confirmatory data | Descriptive counts + CI only; no p-value or conclusion |
| D-7 | Publication scope and consent | All completed sessions with labels; participants = owner/consenting team; waveforms included |
| D-8 | Research DB backup location | Nightly local + owner-chosen second location |
| D-9 | Sanitized firmware copy in the repo (under `hardware/`) with pre-existing-work disclosure | Recommended, only after explicit approval and a secrets scan |
| D-10 | Competition category | Frankenstein |
| D-11 | Data license | CC BY 4.0 (to confirm) |
| D-12 | Hardware access on request | Owner to decide whether a device can be provided |
| D-13 | Scientific parameters still TBD | QC thresholds, nonce fraction, tie rule, features and hyperparameters, minimal reporting wording, N (100 + 100 provisional), ITI (≥ 10 s), window (6 s) — all provisional until hardware validation, then locked in the protocol |
| D-14 | Prediction display timing for the participant | Show at reveal together with the outcome (proposal) |
| D-15 | Engineering/simulated bundles on the Showcase | Plus; optional |
| D-16 | Custom Kiro agent or other Kiro features to showcase | Optional (e.g., an integrity-reviewer agent); MCP not required |

### 12.3 Unverified assumptions
VPS capacity and configuration (§7.4); rules may change (re-check); ESP32 behavior on 6 s windows over real Wi-Fi; adequacy of a 10 s ITI; Showcase memory footprint (estimates); consent to publish waveforms; bundle size (estimate: 200 trials × 300 samples ≈ a few MB).

### 12.4 Main risks
| # | Risk | Mitigation |
|---|---|---|
| R-1 | No authentic data in time | Early real experiment (M3), exploratory reports at any N, contingency rules |
| R-2 | Judges cannot verify physical authenticity | Explicit Proof Panel limits, hardware video, open data and verifier |
| R-3 | Null result looks underwhelming | The product is the evidence and integrity experience; null explained, not hidden |
| R-4 | Sponsor requests physical hardware access | Document hardware; decide in advance (D-12); software verification path works without it |
| R-5 | Stage One theme-fit with a non-Halloween design | Category narrative (Frankenstein); keep theme link explicit in the write-up |
| R-6 | Credentials or legacy files leak into a public repo | `.gitignore` before `git init`, scans in hooks and CI, rotate the Wi-Fi password |
| R-7 | Playback misread as new random event | Mandatory banners, two clocks, wording, tests |
| R-8 | Shared VPS conflicts or Showcase outage during judging | Isolation, static artifact, optional Pages mirror, monitoring, contract/domain check |
| R-9 | Privacy of physiological data | Pseudonyms, consent, allow-list, supersession for removal |
| R-10 | Scope in 27 days | Tiering, cut line, early skeleton |
| R-11 | Interrupted trials erode the confirmatory sample | Locked policy, attempt cap, disclosure |
| R-12 | Cross-language hash mismatch (Python vs TS) | Integers and strings only in hashed records; golden-vector tests |
