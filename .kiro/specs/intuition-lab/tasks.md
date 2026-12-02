# Implementation Plan — Intuition Lab

Basis: `requirements.md` v0.3, `design.md` v0.2 (corrections applied), `docs/ARCHITECTURE_PROPOSAL.md` v0.3. Deadline: **Dec 4, 2026, 14:00 PT (22:00 UTC)**; internal submission target **Dec 3**.

## Conventions

- **Task format:** `Deliver` (files/behavior), `Accept` (executable check), `Depends`, `Req` (requirement ids). Every task that adds behavior includes its tests in the same task; a task is *done* only when its `Accept` check passes on Windows 10 (Linux in CI once available), `ruff`/`mypy`/`eslint`/`vue-tsc` are clean for touched code, and `docs/KIRO_USAGE.md` has a line about what Kiro contributed.
- **Markers:** `[AUTH]` = requires explicit owner authorization (Git init, anything published, deployment). `[HUMAN]` = needs the owner's hands (hardware, consent, recording, accounts). Everything else is autonomous routine engineering; no further approvals are needed for internal interfaces, error handling, configuration, packaging or documentation.
- **Safety rules for every task:** never print or copy secrets; never read or copy `_reference/` into project files; do not run `git init`, stage, commit, push, publish data or deploy without `[AUTH]`; never fabricate measurements or outcomes (simulated data always carry `provenance=simulated`).
- **Parallel tracks:** *Engine* (M1→M3), *Hardware* (M2, starts right after M0), *Showcase pipeline* (M7 skeleton from M1.6), *AI/Stats* (M4, M6), *Lab UI* (M5), *Playback/Proof* (M8). The critical path is marked ★.

## Schedule and critical path

| Milestone | Window | Gate (done when) |
|---|---|---|
| M0 Kiro workspace & skeleton | Nov 8–10 | `scripts/test` and both frontend builds run; steering + hooks active |
| M1 Core & storage ★ | Nov 9–13 | canonical/golden vectors, clocks, schema + triggers, chain: tests green |
| M2 Hardware bring-up ★ | Nov 10–14 (parallel) | **first real ESP32 payloads captured and QC-evaluated** |
| M3 Engine ★ | Nov 12–17 | simulated session via CLI incl. crash recovery; `verify-demo` v1; **first real ESP32 trials in the research DB** |
| M4 Early real experiment + statistics ★ | Nov 17–20 | ≥ 20 real revealed trials, exploratory report, backup verified |
| M5 Lab API + UI | Nov 14–24 | participant + operator flow against simulated and real source |
| M6 AI Studio ★ | Nov 18–24 | trained candidate, freeze, explanation, baselines |
| M7 Bundle + Showcase pipeline ★ | Nov 11–25 | skeleton path local → static build → container config; real bundle verified |
| M8 Playback + Proof + Showcase pages ★ | Nov 18–Dec 1 | real bundle playable with Proof Panel |
| M9 Protocol lock + campaign ★ | Nov 25–Dec 1 | training → freeze → confirmatory (100/130) |
| M10 Release | Dec 1–3 | published, deployed, rollback rehearsed, submission ready |

---

- [ ] 0. **M0 — Kiro workspace and project skeleton**
  - [x] 0.1 Steering files
    - Deliver: `.kiro/steering/scientific-integrity.md` (order capture→predict→commit→generate→reveal, no outcome access in predictor/recovery, frozen model, no post-hoc exclusion, provisional ⟨P⟩ parameters), `honest-claims.md` (wording catalogue, forbidden phrases), `repo-secrets-publication.md` (never read/copy `_reference/`, no Git/publish/deploy without authorization, allow-list export), `windows-linux-conventions.md` (PowerShell, pathlib, UTF-8, no Docker locally).
    - Accept: files exist with front-matter and link to requirement ids; a spot check in a Kiro chat confirms they are loaded.
    - Req: 34.2, 33
  - [x] 0.2 Backend skeleton and tooling
    - Deliver: `backend/pyproject.toml` (extras `lab`, `train`, `dev`), package layout from design §2.1 with empty modules, `il` CLI entry (`il --version`), `pytest`/`ruff`/`mypy` config, `scripts/test.ps1|.sh`, `scripts/lint.ps1|.sh`, `tests/` tree incl. `tests/golden/`.
    - Accept: `scripts\test.ps1` runs one smoke test; `scripts\lint.ps1` clean.
    - Req: 28, 26.4
  - [x] 0.3 Safety scanner (works without Git)
    - Deliver: `il scan-secrets` — forbidden-path check (`_reference/`, `data/`, `*.db`, `.env*`), credential/address patterns (private IPv4, `*.local`, MAC, "password"/"ssid" keywords) and the local `data/denylist.txt`; reports file + rule id only, never the match.
    - Accept: unit tests with planted fake secrets in a temp tree are detected; running on the project tree passes; output contains no matched text.
    - Req: 33.3–33.4
  - [x] 0.4 Hooks (Kiro)
    - Deliver (via `createHook`): (a) on save of `backend/src/intuition_lab/{core,engine,storage,ai,rng,bundle,playback}/**` run the fast architecture/ordering/confidentiality tests; (b) before commit or on file create/save run `il scan-secrets`; (c) confirmation prompt before edits to locked protocol files, frozen model artifacts, `storage/schema` triggers and `showcase-data/`.
    - Accept: each hook fires once on a planted trigger and its result appears in the chat; documented in `docs/KIRO_USAGE.md`.
    - Depends: 0.2, 0.3. Req: 34.3
  - [x] 0.5 Frontend skeleton
    - Deliver: `frontend/` Vite + Vue 3 + TS + Pinia + Router (hash history), two entries (`src/lab`, `src/showcase`), shared design-tokens stub, ESLint with `no-restricted-imports` (showcase ↛ lab), `IL_LAB_ONLY` sentinel in lab modules, Vitest smoke test, `build:lab`, `build:showcase`, `scripts/showcase-guard` (fails if sentinel or `/api/` found in showcase `dist/`).
    - Accept: both builds succeed; guard passes on showcase `dist/` and fails on a planted violation.
    - Req: 1.3–1.4, 21
  - [x] 0.6 Architecture test harness
    - Deliver: `tests/architecture/` AST import-boundary tests encoding design §2.2 (engine→core only, ai.inference/features isolation, rng isolation, recovery without rng, vault importers, no float literals in hashed-record builders, no direct `time` use outside clocks).
    - Accept: tests pass on the skeleton and fail on planted violating modules.
    - Req: 2.6, 4.7, 26.3
  - [x] 0.7 Documentation scaffolding
    - Deliver: `docs/KIRO_USAGE.md` (running log: specs, steering, hooks, PBT, what Kiro changed), `docs/adr/` with ADR-001 modular monolith, ADR-002 static Showcase, ADR-003 IL-CJSON, ADR-004 recovery policy.
    - Accept: files exist and are linked from README stub.
    - Req: 34.5, 34.7
  - [ ] 0.8 [AUTH] Git initialization
    - Deliver (only after owner authorization): `git init`, verify with `git status --ignored` that `_reference/`, `data/`, env files are ignored and `.kiro/` is tracked, first commit.
    - Accept: `git check-ignore` confirms ignored paths; `.kiro` listed by `git ls-files`.
    - Req: 27.1, 33.1–33.2

- [ ] 1. **M1 — Core domain and storage ★**
  - [-] 1.1 IL-CJSON v1 and SHA-256 helpers + golden vectors
    - Deliver: `core/canonical.py` (hand-written encoder: ASCII-only output, lowercase `\u` escapes, UTF-16 code units, DEL/U+2028/astral handling, key order by UTF-16 code unit, float/`-0`/lone-surrogate/non-ASCII-key rejection), `core/hashing.py`, generator script and `tests/golden/{canonical_v1,sha256_v1}.json`, pytest loader; verification rule `canonical(parse(text)) == text`.
    - Accept: `pytest tests/unit/test_canonical.py tests/property/test_canonical_props.py` — all golden and generated cases pass.
    - Req: 20.5, 11.5
  - [ ] 1.2 Fixed-point math
    - Deliver: `core/fixed.py` (floor division with defined semantics, `isqrt`, rounding, SCALE helpers) + `tests/golden/fixed_math_v1.json`.
    - Accept: golden and property tests (identities, monotonicity, no float use).
    - Depends: 1.1. Req: 11.5–11.6
  - [x] 1.3 Clocks
    - Deliver: `core/clock.py` with `SystemClock`, `VirtualClock` (tick, `sleep` without waiting, `new_run()` reset/downtime), `Clock` protocol.
    - Accept: property tests — strictly increasing readings, deterministic, sleep advances exactly, `new_run` changes run id and resets monotonic.
    - Req: 5, 10.2
  - [x] 1.4 Core types, errors, ports, `SealedOutcome`
    - Deliver: `core/{types,errors,ports,sealed}.py` as in design §2.3 and §3.3.
    - Accept: tests that `repr/str/format/json` of `SealedOutcome` never reveal the value; mypy strict on `core`.
    - Req: 3.1, 4.4
  - [x] 1.5 Schema migration 001, `Db`, `db_kind` guard
    - Deliver: `storage/schema.sql` (tables, `legal_transitions`, `state_event_map`, all triggers and views from design §5), `storage/migrate.py`, `storage/db.py` (single writer executor, `BEGIN IMMEDIATE`, WAL, `synchronous=FULL`, readers read-only), `il db migrate`.
    - Accept: trigger tests — illegal transition, outcome before/without commitment, double outcome, UPDATE/DELETE on immutable tables, non-gapless seq, provenance CHECKs, confirmatory prerequisites, wrong `db_kind`.
    - Depends: 1.4. Req: 2.3–2.5, 4.1, 4.3, 10.5
  - [x] 1.6 `append_event`, chain and record hashing ★
    - Deliver: `storage/chain.py` (`append_event`, genesis, verify-chain), record builders for commitment/outcome/reveal (salted, no seq inside), golden `chain_v1.json`, `commit_record_v1.json`.
    - Accept: property tests — fault injected between statements leaves pre- or post-state only; seq gapless; chain verifies; any single-field tamper detected; hashes in public payloads do not reveal label/outcome (brute-force test over both values).
    - Depends: 1.1, 1.5. Req: 2.9, 20.1–20.4
  - [-] 1.7 Repositories and `OutcomeVault`
    - Deliver: `storage/repos.py` (no outcome/label methods), `storage/vault.py`, views `v_trial_public`, `v_revealed_trials`.
    - Accept: architecture test restricts importers of `vault`; read tests confirm `v_trial_public` has no label/outcome columns.
    - Depends: 1.5. Req: 3.1–3.5
  - [ ] 1.8 Protocol model and lock
    - Deliver: `core/protocol.py` (schema, draft defaults flagged ⟨P⟩, enumerated void/interruption reasons), `lock_protocol` (canonical hash, event, immutable row), `il protocol show|lock`.
    - Accept: lock is idempotent, locked protocol immutable, draft editable, hash stable across platforms (golden).
    - Depends: 1.6. Req: 12.1–12.2, 4.11
  - [ ] 1.9 Participants and consent storage
    - Deliver: `participants` repo, `public_consent` recording event, `il participant add|consent`.
    - Accept: tests for single participant, multiple participants allowed, consent absent ⇒ flag false.
    - Depends: 1.6. Req: 19.1–19.2

- [ ] 2. **M2 — Hardware bring-up (earliest real data) ★**
  - [x] 2.1 Parser, window and QC (pure)
    - Deliver: `devices/esp32/parser.py`, `signal/window.py`, `signal/quality.py` (design §6.4–6.5; versions `parser_version`, `qc_version`), fixtures in `tests/fixtures/esp32/` (valid, short, extra rows, malformed, stale, saturated, flat, empty).
    - Accept: unit + property tests (round-trip generated payloads; malformed lines always counted; QC reproducible from bytes + metadata; first-N window rule).
    - Depends: 0.2. Req: 7.5, 8, 9
  - [x] 2.2 Adapter, nonce allocator and fake transport
    - Deliver: `devices/esp32/{adapter,transport,nonce}.py` (real UDP/TCP transport, bounded retries, no `S` resend, download-only-after-`E`, retry download only), in-process `FakeEsp32Transport` with firmware semantics and fault flags (drop `S`/`E`/`M`, stale buffer, short, extra, corrupt, timeout); config from `IL_ESP32_*` / `.env.local`.
    - Accept: adapter tests against the fake for every fault; nonce never equals previous; no `S` sent twice outside the retry burst.
    - Depends: 1.3, 2.1. Req: 7, 8
  - [x] 2.3 [HUMAN] CLI bring-up on the real device ★
    - Deliver: `il device self-test` and `il device capture --seconds 6 --out data/validation/<ts>.raw` (raw bytes + metadata JSON, no database needed), `.env.example` with placeholders.
    - Accept: owner runs it on the W540 + ESP32; ≥ 10 real captures stored; summary shows n_total, effective rate, nonce fraction, QC verdict; no secrets printed.
    - Depends: 2.2. Req: 7, 36.1
  - [-] 2.4 Hardware validation note
    - Deliver: `docs/HARDWARE_VALIDATION.md` (effective rate, download latency, stale/failed rate over ≥ 20 captures, plausibility, proposed revisions of window/baseline/ITI/QC thresholds ⟨P⟩), a validation-recording import into `recordings` once M1 is ready.
    - Accept: document contains measured numbers from task 2.3 and a list of proposed parameter changes.
    - Depends: 2.3. Req: 36

- [ ] 3. **M3 — Experiment engine ★**
  - [x] 3.1 Transaction layer T1–T8
    - Deliver: `engine/trial.py` `TrialStore` implementing design §4.2.1–4.2.2 exactly (events, records, state updates, salts, `capture_qc`, commit/outcome/reveal sequences), fault points (`mid_commit_tx`, `mid_outcome_tx`, …).
    - Accept: tests for each transition; atomicity property tests (fault between statements ⇒ no partial state); state–event consistency property; `CAPTURING` durable before the device call (spy test).
    - Depends: 1.6, 1.7. Req: 2.9, 4.4, 9.5
  - [ ] 3.2 `SimulatedSource` on the injected clock
    - Deliver: `devices/simulated/{source,generator}.py` (same text payload, same persistence/parse/QC path, faults), clock-driven timing per design §7.
    - Accept: property test 14 — recorded durations equal simulated window + margin, effective rate ≈ nominal, strictly increasing mono, no real time elapsed (runtime bound); provenance `simulated` set.
    - Depends: 1.3, 2.1. Req: 10
  - [ ] 3.3 Features v1, constant model inference, CSPRNG generator
    - Deliver: `signal/features.py` (integer arithmetic, 7 features), `ai/inference.py` + `constant` family, `rng/generator.py` (`secrets.randbits(1)`, mapping), goldens `features_v1.json`, `model_score_v1.json`.
    - Accept: golden/property tests; mocked bit source proves mapping; predictions independent of any outcome store (poisoned-table test).
    - Depends: 1.2, 1.4. Req: 6, 11, 2.6
  - [-] 3.4 `TrialRunner` and `SessionRunner`
    - Deliver: orchestration T0–T8, QC void in T3b, attempts cap, auto-run with ITI via `clock.sleep`, abort pre-commit, close/auto-close, policy checks (protocol locked, model bound, device lease), post-commit failure ⇒ `INTERRUPTED_POST_COMMIT` without retry.
    - Accept: integration tests with simulated source: nominal, QC fail, device error, DB failure after commit, cap reached; no sleep/IO between commit return and draw (instrumented).
    - Depends: 3.1–3.3. Req: 2, 4.5–4.9, 12.8
  - [-] 3.5 Recovery service and crash suite ★
    - Deliver: `engine/recovery.py` (design §4.4; no generator), `FaultInjector` with `SimulatedCrash`, in-process crash tests at every fault point, subprocess `os._exit` tests at `after_commit`, `after_draw`, `after_outcome_persisted`.
    - Accept: cases a–d from R4.6 hold; poisoned generator never called; `recovered_reveal` derived from run ids; counts correct.
    - Depends: 3.4. Req: 4.6–4.10
  - [ ] 3.6 Service-level confidentiality
    - Deliver: `TrialQuery` services returning `TrialView`/`RevealedTrialView`, allow-list log formatter, reveal idempotency.
    - Accept: tests iterate all states and assert no label/outcome in any returned object, serialized JSON or captured log.
    - Depends: 3.4. Req: 3
  - [ ] 3.7 Stateful property test of the engine
    - Deliver: Hypothesis `RuleBasedStateMachine` (start, advance, crash_and_restart, reveal, abort) with invariants (one terminal state, ordering, attempts ≤ cap, outcome only after commit, recovery never draws).
    - Accept: runs in `ci` profile; `deep` profile documented.
    - Depends: 3.5. Req: 2.8, 26.5
  - [ ] 3.8 CLI session runner (text UI) ★
    - Deliver: `il session create|run|status|reveal-pending` with `--source simulated|esp32`, printing sealed/commit-hash status, revealing at the end of each trial; no web UI required.
    - Accept: a 10-trial simulated session completes; with the real device it yields trials in `data/research.db` (executed in M4).
    - Depends: 3.4, 2.3. Req: 37.1
  - [ ] 3.9 `verify-demo` v1 and `scripts/verify`
    - Deliver: `il verify-demo` (temp dir, VirtualClock, small targets, faults, crash scenarios, report JSON/HTML with the SIMULATED banner and check ids), `scripts/verify.ps1|.sh`.
    - Accept: `scripts\verify.ps1` passes end-to-end without hardware or network in < 2 min; report header is the required banner.
    - Depends: 3.5, 3.7. Req: 26.1–26.3

- [ ] 4. **M4 — Early real experiment and statistics ★**
  - [ ] 4.1 Statistics, power and reports
    - Deliver: `research/{stats,power,reports,rng_health}.py` (exact binomial, Clopper–Pearson by bisection, power/rejection region, exploratory and confirmatory reports, INCOMPLETE rule, interruption block with sensitivity bounds, recovered-reveal sensitivity), `il report`.
    - Accept: tests vs reference values and SciPy cross-check (dev), n=100 region `k≥61|k≤39`, power ≈ 13/46/83 %; `-m slow` Monte-Carlo (false-positive ≤ α, CI coverage); N=0 handled.
    - Depends: 3.4. Req: 13
  - [ ] 4.2 Backup tooling
    - Deliver: `il backup` (SQLite backup API → `integrity_check` → optional external dir), `il backup verify`, Windows Task Scheduler instructions in `docs/`.
    - Accept: backup/restore round-trip test; warning when no external target configured.
    - Depends: 1.5. Req: 32
  - [ ] 4.3 [HUMAN] First real exploratory session ★
    - Deliver: protocol draft (⟨P⟩ values from 2.4), participant row, session phase `training`, constant baseline model, ≥ 20 trials via `il session run --source esp32`; backup; exploratory report.
    - Accept: ≥ 20 revealed trials (or documented void/interrupted counts), all stored in `research.db` with `provenance=esp32`; `il report` works; `il verify-demo` still green.
    - Depends: 3.8, 4.1, 4.2, 2.4. Req: 37

- [ ] 5. **M5 — Lab API and UI**
  - [ ] 5.1 FastAPI app, security, SSE
    - Deliver: `api/app.py` factory, Host/Origin/header middleware, capabilities, `healthz`, error mapping, SSE with `Last-Event-ID` replay, allow-listed `TrialEvent`.
    - Accept: API tests — foreign Origin rejected, wrong Host rejected, SSE resume, no CORS; binds `127.0.0.1` by default.
    - Depends: 3.6. Req: 1.5–1.7, 16.6
  - [ ] 5.2 Routers: device, protocol, sessions, trials, participants
    - Deliver: endpoints from design §10.1 with Pydantic schemas (`TrialView` without label/outcome), run/stop, abort, reveal.
    - Accept: **confidentiality matrix test** (every state × every route/stream × logs) passes.
    - Depends: 5.1. Req: 3.6, 16
  - [ ] 5.3 OpenAPI → TypeScript types
    - Deliver: generation script and CI drift check.
    - Accept: `npm run types:check` fails on a planted schema change.
    - Depends: 5.2. Req: 16.6
  - [ ] 5.4 Lab UI shell and Laboratory section
    - Deliver: router, capabilities store, design tokens (graphite/paper, accent, RED◆/BLACK■ with text), banners (provenance/phase), Laboratory: Device status + self-test, Captures viewer (waveform with baseline/analysis shading, QC verdict), Demo Mode layout.
    - Accept: Vitest component tests; manual run against the simulated source.
    - Depends: 5.2, 0.5. Req: 16.1, 35
  - [ ] 5.5 Experiment section ★
    - Deliver: Sessions, Run (operator console, interruption banners), `/participant` fullscreen screen (IDLE→PREPARE→CAPTURE→SEALED→OUTCOME_SEALED→REVEAL; VOID/INTERRUPTED states), SSE store.
    - Accept: component tests for each UI state; manual end-to-end with simulated source; Playwright smoke (Should).
    - Depends: 5.2, 5.4. Req: 16.2, 15.3
  - [ ] 5.6 Research section (Lab)
    - Deliver: Reports (exploratory/confirmatory with power statement), Trials, Interruptions, Verify (chain/bundle check page — Should).
    - Accept: pages render real report JSON from 4.1; incomplete-campaign label tested.
    - Depends: 4.1, 5.4. Req: 16.4, 13

- [ ] 6. **M6 — AI Studio ★**
  - [ ] 6.1 Model artifact, inference, explanation
    - Deliver: `ai/artifact.py` (schema, canonical JSON, hash), `ai/inference.py` (`linear-fixed`, exact integer score, tie rule), `ai/explain.py`, golden `model_score_v1.json`.
    - Accept: determinism across processes; explanation sums to score; golden vectors.
    - Depends: 3.3. Req: 11
  - [ ] 6.2 Training pipeline
    - Deliver: `ai/training.py` (labelled revealed training trials from closed sessions, standardization, L2 logistic regression, forward-chaining CV, fixed-point conversion + float/fixed label agreement check), `il ai train`.
    - Accept: on synthetic null data accuracy ≈ chance; on planted-signal synthetic data (test-only) learns it; conversion check rejects a broken artifact; refuses confirmatory data and frozen protocols.
    - Depends: 6.1, 4.3. Req: 12.4–12.6, 12.9
  - [ ] 6.3 Registry, activation, freeze
    - Deliver: model rows, `active_candidate`, `freeze_model` (rules from design §4.7), `il ai freeze`, API routes.
    - Accept: policy tests — freeze only for locked protocol/candidate/closed training sessions; training after freeze ⇒ 409; confirmatory session requires frozen model.
    - Depends: 6.2, 1.8. Req: 12.1–12.3
  - [ ] 6.4 Baselines
    - Deliver: `ai/baselines.py` (always-RED/BLACK, alternating, previous-outcome, training-majority) wired into reports.
    - Accept: unit tests with hand-computed sequences.
    - Depends: 4.1. Req: 14.1–14.2
  - [ ] 6.5 AI Studio UI (Lab)
    - Deliver: Features, Models (versions/status/metrics), Train, Freeze (with confirmation), Explain, Baselines.
    - Accept: component tests; freeze UI blocked for non-eligible models.
    - Depends: 6.3, 5.4. Req: 16.3, 11.7

- [ ] 7. **M7 — Bundle, verification and Showcase delivery path ★**
  - [ ] 7.1 Bundle schema v1, allow-list export and verifier
    - Deliver: `bundle/{schema,export,verify}.py` — acyclic manifest/approval hashing (design §12.2), allow-list serializers, `il verify-bundle`, tamper fixtures (record, order, payload, model, chain, manifest, approval, extra/missing file).
    - Accept: property/unit tests detect every tamper; `bundle_sha256` stable under re-export; directory listing equals manifest ∪ {manifest, approval}.
    - Depends: 1.6. Req: 17, 20
  - [ ] 7.2 Development fixture bundle (labelled DEV FIXTURE)
    - Deliver: generator producing a small **simulated** bundle from `verify-demo` output; marked `dev_fixture=true`; kept out of `showcase-data/`.
    - Accept: `il verify-bundle` passes on it; build for release fails if it is included.
    - Depends: 3.9, 7.1. Req: 17.7, 18.5
  - [ ] 7.3 `build-showcase`
    - Deliver: `bundle/build_showcase.py` — verification, recomputed statistics vs Lab report, per-trial `TrialTimeline` JSON, raw payload copies, `files.json`/`catalog.json` layering, downloads zip + `.sha256`, build report per Proof category.
    - Accept: build on the fixture; mismatched statistics fail the build; output deterministic (repeat build identical hashes).
    - Depends: 7.1, 8.2a (timeline schema). Req: 21.2
  - [ ] 7.4 Showcase frontend skeleton with integrity-checked data client
    - Deliver: About, catalog and session list pages, `data-client` (WebCrypto hash check against `files.json`), error page on mismatch, banners, `showcase-guard` in CI script.
    - Accept: Vitest — tampered file refuses to render; guard passes; works from `vite preview` on `localhost`.
    - Depends: 0.5, 7.3. Req: 21.3–21.7
  - [ ] 7.5 Container and web server configuration
    - Deliver: `infrastructure/docker/showcase/{Dockerfile,nginx.conf,compose.yml}` per design §16.1 (GET/HEAD only ⇒ 405, CSP, immutable caching, `/healthz`, read-only rootfs, limits, loopback port).
    - Accept: config linted; verified in CI by smoke test (Docker is not required locally); local fallback `scripts/showcase-local` serves the same `dist/`.
    - Depends: 7.4. Req: 29.2–29.3
  - [ ] 7.6 CI workflows
    - Deliver: `.github/workflows/{ci,bundle-verify,release,deploy}.yml` per design §16.3 (Windows + Linux matrix, `verify-demo`, showcase-guard, bundle-verify with CI-secret deny-list, tag release, gated manual deploy).
    - Accept: workflow YAML validated locally with available linters; first real run happens after Git is authorized (8.x); no workflow deploys on ordinary pushes.
    - Depends: 7.5, 0.5. Req: 30
  - [ ] 7.7 Deploy and rollback scripts
    - Deliver: `infrastructure/deploy/{deploy.sh,rollback.sh,smoke.sh}` (pull by digest, up, smoke, auto-rollback, `current`/`previous` records), edge-proxy snippet template, `docs/DEPLOYMENT.md`.
    - Accept: shell scripts linted (shellcheck if available) and dry-run mode tested with a stub container runner.
    - Depends: 7.5. Req: 29.4–29.5, 30.4–30.5
  - [ ] 7.8 [HUMAN] VPS inspection and hostname
    - Deliver: owner runs `docs/VPS_INSPECTION.md` and provides sanitized results and the chosen hostname; agent adapts edge snippet and compose port.
    - Accept: `docs/DEPLOYMENT.md` records results; no change was made on the server by this task.
    - Req: 29.1
  - [ ] 7.9 [AUTH] First deployment of the skeleton
    - Deliver (after 7.6–7.8 and explicit authorization): publish the DEV-FIXTURE-bannered skeleton to the VPS behind the chosen hostname via the gated process.
    - Accept: pages load over HTTPS, `POST` ⇒ 405, security headers present, rollback rehearsed once.
    - Depends: 7.6, 7.7, 7.8, 0.8. Req: 29, 30

- [ ] 8. **M8 — Playback, Proof Panel and Showcase pages ★**
  - [ ] 8.1 TypeScript verifiers and shared golden tests
    - Deliver: `shared/verify/{canonical,sha256,chain,score,fixed}.ts` (BigInt), Vitest suites loading the same `tests/golden/*.json`, CI meta-test that every vector file is consumed by both languages.
    - Accept: all Python-generated vectors pass in Vitest; planted divergence fails the meta-test.
    - Depends: 1.1, 1.2, 1.6, 6.1. Req: 20.5, 23.3–23.4
  - [ ] 8.2 Timeline builder and playback engine
    - Deliver: `playback/timeline.py` (a: `TrialTimeline` schema), `shared/playback/` TS engine (`viewAt(timeline, playhead, speed)`, display schedule, reveal gate, two clocks, "skipped"/"not to scale" labels), ESLint rule banning `Math.random`/`crypto.getRandomValues` there.
    - Accept: fast-check properties — state depends only on `(timeline, playhead)`; scrubbing never reorders; no outcome before the gate; no network writes.
    - Depends: 7.1. Req: 22
  - [ ] 8.3 Evidence Tape and playback controls
    - Deliver: `EvidenceTape` (Signal/Protocol/Proof tracks), `PlaybackControls` (keyboard operable, speeds, step, scrub, deep links), banners and clocks.
    - Accept: component tests; keyboard-only walkthrough; reduced-motion mode.
    - Depends: 8.2, 5.4. Req: 22.3–22.7, 35
  - [ ] 8.4 Proof Panel
    - Deliver: five-category panel (browser checks: commit hash, payload hash, manifest/files hash, chain, score-from-features; build-time report; limits text), no combined badge.
    - Accept: Vitest with tampered fixtures failing in the correct category; panel text reviewed against requirement 23.
    - Depends: 8.1, 7.3. Req: 23
  - [ ] 8.5 Showcase pages
    - Deliver: Experiment (catalog, neutral trial picker, playback), AI Studio (models, features, coefficients, explanation, baselines, training/validation results), Research (stats, CI plot, power statement, interruptions + sensitivity bounds, downloads), Laboratory (waveforms, parameters, QC, metadata), Verify page.
    - Accept: pages render the fixture bundle; incomplete-campaign label and "H0 expected" line present; manual 3-minute walkthrough.
    - Depends: 8.3, 8.4, 7.4. Req: 24
  - [ ] 8.6 Design polish and accessibility
    - Deliver: tokens, light/dark themes, typography (self-hosted open fonts), chart styling, responsive layouts, contrast and focus review, optional automated a11y check.
    - Accept: contrast checks documented; keyboard walkthrough of both builds; no third-party requests (CSP test).
    - Depends: 8.5. Req: 35
  - [ ] 8.7 Offline fallback
    - Deliver: `scripts/showcase-local.ps1` (build-showcase + serve on `localhost`) and docs.
    - Accept: runs with the network disabled; WebCrypto checks work.
    - Depends: 8.5. Req: 21.6
  - [ ] 8.8 Engineering (simulated) bundles — Should
    - Deliver: pre-recorded simulated bundles (state-machine walk-through, device failure void, crash interruption) in a separate namespace with distinct banner and no hit-rate statistics.
    - Accept: build refuses to place them in the real set; UI shows the banner.
    - Depends: 8.5, 3.9. Req: 25

- [ ] 9. **M9 — Protocol lock and campaign ★**
  - [ ] 9.1 Preregistration document and lock
    - Deliver: final ⟨P⟩ values from 2.4/4.3 in the protocol file, `docs/PREREGISTRATION.md` (rendered from the protocol), recovery/exclusion policy included, `il protocol lock`.
    - Accept: lock hash recorded; `protocol.lock.json` emitted; no ⟨P⟩ value changed afterwards (trigger).
    - Depends: 1.8, 4.3. Req: 4.11, 12.1–12.2
  - [ ] 9.2 [AUTH] Publish protocol-lock hash
    - Deliver: owner commits `protocol.lock.json` (and later the model-freeze hash) to the public repository.
    - Accept: file present in repo history before the confirmatory phase starts.
    - Depends: 9.1, 0.8. Req: 12.10
  - [ ] 9.3 [HUMAN] Training campaign and freeze
    - Deliver: ≥ 100 revealed training trials (esp32), `il ai train` → candidate, `il ai freeze`, backups.
    - Accept: frozen model hash recorded; training attempts blocked afterwards; backup restore verified once.
    - Depends: 9.1, 6.3, 4.2. Req: 12
  - [ ] 9.4 [HUMAN] Confirmatory campaign
    - Deliver: confirmatory session (target 100 revealed, max 130 started), interruption policy as locked; reports.
    - Accept: session auto-closes; confirmatory report (complete, or `INCOMPLETE — no confirmatory inference`); interruption disclosure present; backup after the session.
    - Depends: 9.3. Req: 4, 12, 13
  - [ ] 9.5 [HUMAN] Consent record for publication
    - Deliver: separate explicit public-disclosure consent recorded via `il participant consent` (consent document kept privately).
    - Accept: export gate opens only after this record exists.
    - Req: 19.2

- [ ] 10. **M10 — Release and submission**
  - [ ] 10.1 Real export, publish-check and approval
    - Deliver: `il export check|build|approve` for the real sessions (consent gate, deny-strings, recomputation), bundle in `data/export/`.
    - Accept: publish-check clean; `il verify-bundle` passes; approval recorded.
    - Depends: 7.1, 9.4, 9.5. Req: 17, 18
  - [ ] 10.2 [AUTH] Publish bundle and build the real Showcase
    - Deliver: bundle copied to `showcase-data/` via reviewed PR; CI `bundle-verify`; `build-showcase` on real data; DEV FIXTURE excluded.
    - Accept: Showcase shows real sessions with correct provenance; release build rejects fixtures.
    - Depends: 10.1, 7.6. Req: 18.3–18.5
  - [ ] 10.3 [AUTH] Tag, deploy and rehearse rollback
    - Deliver: tag `v1.0.0`, release workflow, gated deploy to the VPS, rollback rehearsal, uptime check configured.
    - Accept: public URL serves the release; rollback to previous digest verified; smoke checks green.
    - Depends: 10.2, 7.9. Req: 30, 31
  - [ ] 10.4 README, limitations and disclosures
    - Deliver: README (quickstart for `scripts/verify`, local Showcase, Lab setup for hardware owners), Limitations, pre-existing work section, hardware description without secrets, `docs/KIRO_USAGE.md` finalized, license and dependency/font license check, remote-demonstration script for the real ESP32.
    - Accept: a clean-clone dry run of `scripts/verify` passes; README links work; no secrets (scanner clean).
    - Depends: 3.9, 8.5. Req: 14.5, 27, 34.5
  - [ ] 10.5 [HUMAN][AUTH] Sanitized firmware copy
    - Deliver: new file under `hardware/firmware/` with placeholders and the pre-existing-code header, manual review checklist completed by the owner (no network name/password/addresses, distribution rights).
    - Accept: `il scan-secrets` clean; owner confirms review; only then included in the repository.
    - Req: 27.2
  - [ ] 10.6 [HUMAN] Demo video and submission package
    - Deliver: < 3 min video (Showcase playback + real hardware footage), text description, Kiro write-up, category, URLs; submission checklist in `docs/SUBMISSION_CHECKLIST.md` (re-verify rules, deadlines in PT/UTC).
    - Accept: video public on YouTube; all links work; submitted by Dec 3 (hard limit Dec 4, 14:00 PT).
    - Req: 27.4–27.8
  - [ ] 10.7 Release freeze and availability
    - Deliver: freeze tag, uptime check, reminders (certificate, domain, VPS contract) to cover at least until Jan 29, 2027 (buffer to Feb 28, 2027), `docs/AVAILABILITY.md`.
    - Accept: checklist complete; only availability fixes allowed afterwards.
    - Depends: 10.3. Req: 31

---

## Cut line (if time runs short)
1. Cut first: 8.8 Engineering bundles, Playwright, in-browser feature/statistics re-run, Pages mirror, a11y automation, fake-ESP32 network server, Lab `Verify` page, advanced diagnostics.
2. Then simplify: AI Studio training UI (keep CLI `il ai train/freeze`), Lab Research pages beyond Reports.
3. Never cut: M1, M2, M3 (ordering, atomicity, recovery, confidentiality), M4 (real data), freeze + confirmatory evaluation, 7.1/7.3/7.4 (bundle + static Showcase), 8.2/8.4 (playback + Proof), `scripts/verify`, scanners, honest statistics and limitations.

## Requirement coverage check
R1: 0.5, 5.1, 7.4–7.5 · R2: 1.5–1.6, 3.1, 3.4 · R3: 1.7, 3.6, 5.2 · R4: 3.1, 3.4–3.5, 9.1 · R5: 1.3, 3.1 · R6: 3.3 · R7–R9: 2.1–2.4, 3.1 · R10: 3.2, 8.8 · R11: 3.3, 6.1 · R12: 6.2–6.3, 9.1–9.4 · R13: 4.1 · R14: 6.4, 10.4 · R15: 3.4, 4.3 · R16: 5.x, 6.5 · R17–R19: 7.1, 10.1, 9.5 · R20: 1.6, 7.1, 8.1 · R21–R25: 7.3–7.4, 8.x · R26: 0.6, 3.9 · R27: 0.8, 10.4–10.6 · R28: 0.2 · R29–R31: 7.5–7.9, 10.3, 10.7 · R32: 4.2 · R33: 0.3, 0.8 · R34: 0.1, 0.4, 0.7 · R35: 5.4, 8.6 · R36: 2.3–2.4 · R37: 3.8, 4.3.
