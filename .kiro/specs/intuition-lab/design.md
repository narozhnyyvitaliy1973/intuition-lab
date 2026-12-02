# Design Document — Intuition Lab

**Status:** DRAFT v0.1 for design review. Basis: `requirements.md` v0.3 and `docs/ARCHITECTURE_PROPOSAL.md` v0.3 plus the owner's decisions of 2026-11-07. `tasks.md` and all code are deferred until this design is reviewed.
**Deadline:** Dec 4, 2026, 14:00 PT. **Project root:** `C:\f\proj\kiro\hak`.

## 1. Overview

### 1.1 What is built
- **Local Laboratory (`lab`)**: Windows-native Python 3.12 FastAPI app + Vue 3 SPA. Runs real RED/BLACK experiments with the ESP32, trains and freezes a small model, analyzes results, exports approved data.
- **Public Showcase (`showcase`)**: a static Vue 3 SPA + published JSON data, served by Nginx on the Hetzner VPS. Historical playback of authentic experiments, model and statistics views, in-browser integrity checks, data downloads. No server-side code at runtime, no experiment execution by visitors.
- **Technical verification**: a command anyone can run after cloning, using simulated data only, clearly labelled as not a physiological experiment.

### 1.2 Binding decisions (from the owner)
| Area | Decision |
|---|---|
| Participants | One participant (the author); schema supports more. Real data are published only after a **separate, explicit public-disclosure consent** is recorded. No names/addresses/extra identifiers. |
| Interruptions | Confirmatory target **100 revealed trials**; limit **130 started trials**; interruption rate **> 10 %** ⇒ warning + mandatory disclosure (no automatic invalidation); incomplete/aborted trials stay in the log; exclusion reasons enumerated **before** the confirmatory phase; N < 100 ⇒ "incomplete", descriptive statistics + CI, **no p-value conclusion**. All provisional until locked in the preregistration. |
| Firmware | A sanitized copy may be published in `hardware/firmware/` marked as pre-existing code, after manual review. `_reference/` is never published. |
| Hardware access | No promise of shipping hardware. The design supports **remote demonstration** of the real ESP32 (Lab Demo Mode + screen share/recording). |
| Hosting | Existing Hetzner VPS; hostname and Nginx integration after inspection (deployment prerequisites). |
| Misc | Category Frankenstein; code MIT; approved data CC BY 4.0; deploy by tag with manual confirmation; lab DB backup = local copy + independent external medium (path later); prediction shown **together with the outcome at reveal** but committed earlier; simulation on the Showcase optional; custom Kiro agent optional; MCP only if clearly useful; UI style "modern research laboratory". |

### 1.3 Priorities
1. **Earliest possible real ESP32 data** (critical path).
2. Ordering/recovery/export integrity.
3. Four complete sections: Laboratory, Experiment, AI Studio, Research (both roles).
4. Polish: Evidence Tape playback, Proof Panel.
Scientific parameters in this document are **provisional defaults** (marked ⟨P⟩); they are not an approved protocol until locked (§4.7).

---

## 2. Architecture

### 2.1 Repository layout
```
hak/
  .kiro/{specs/intuition-lab/{requirements,design}.md, steering/, hooks/}
  backend/
    pyproject.toml                 extras: lab, train, dev
    src/intuition_lab/
      core/        types.py, canonical.py, hashing.py, clock.py, errors.py, ports.py, protocol.py, sealed.py
      engine/      runner.py, trial.py, recovery.py, session.py, faults.py
      devices/     esp32/{adapter.py, transport.py, parser.py, nonce.py}, simulated/{source.py, generator.py}
      signal/      window.py, quality.py, features.py
      ai/          inference.py, artifact.py, training.py, freeze.py, baselines.py, explain.py
      rng/         generator.py
      storage/     db.py, schema.sql, migrate.py, repos.py, vault.py, chain.py, backup.py
      research/    stats.py, reports.py, power.py, rng_health.py
      bundle/      schema.py, export.py, publish_check.py, verify.py, build_showcase.py, denylist.py
      playback/    timeline.py
      api/         app.py, security.py, deps.py, sse.py, routers/{device,protocol,sessions,trials,ai,research,playback}.py
      bootstrap.py, cli.py, config.py, version.py
  frontend/
    package.json, vite.config.ts
    src/shared/    design/, components/, playback/, verify/, api-types/, i18n-free text catalog
    src/lab/       main.ts, router.ts, views/, stores/
    src/showcase/  main.ts, router.ts, views/, data-client/
  showcase-data/                   approved bundles (public repo, CODEOWNERS)
  hardware/firmware/               sanitized pre-existing firmware (later, after manual review)
  infrastructure/                  docker/, nginx/, deploy/ (written during implementation)
  scripts/                         dev, test, verify, build-showcase, publish-check (.ps1 + .sh)
  tests/                           unit/, property/, integration/, architecture/, golden/, fixtures/, e2e/
  docs/                            ARCHITECTURE_PROPOSAL.md, OPEN_ISSUES.md, VPS_INSPECTION.md, KIRO_USAGE.md, adr/
```

### 2.2 Dependency rules (enforced by `tests/architecture/`)
```
core            <- everything
engine          -> core only (+ injected ports)
devices         -> core, signal.parser types
signal          -> core
ai.inference    -> core, signal          (NO rng, storage, engine)
ai.training     -> core, signal, ai.*, storage.read-only labelled-trials reader   (lab/train extra only)
rng             -> core, secrets only
storage         -> core
research        -> core, signal, ai.inference/baselines   (no engine, devices, rng)
bundle          -> core, research, storage (read), playback, ai.inference
playback        -> core
api             -> engine, research, bundle, storage, ai, devices via bootstrap
```
- `engine.recovery` shall not reference `core.ports.OutcomeGenerator` nor `rng` (AST test + runtime "poisoned generator" test).
- The Showcase build excludes `api`, `engine`, `devices`, `rng`, `ai.training`; only `bundle.build_showcase` (data builder) runs in CI/dev.
- Frontend: `src/showcase/**` shall not import `src/lab/**` (ESLint `no-restricted-imports`); lab modules carry sentinel constant `IL_LAB_ONLY`; the post-build scan fails if it appears in the showcase `dist/`.

### 2.3 Core ports and types (interfaces)
```python
# core/types.py
Provenance = Literal["esp32", "simulated"]
Phase = Literal["training", "confirmatory", "validation", "demo"]
Label = Literal["RED", "BLACK"]
class TrialState(StrEnum):
    CREATED, CAPTURING, CAPTURED, PREDICTED, COMMITTED, OUTCOME_GENERATED, REVEALED,
    VOID_PRE_COMMIT, INTERRUPTED_POST_COMMIT

@dataclass(frozen=True) class CaptureSpec:  nonce: int; n_samples: int; rate_hz: int; window_s: float
@dataclass(frozen=True) class RawCapture:
    payload: bytes; t_start_mono_ns: int; t_stop_mono_ns: int; run_id: str; source_meta: Mapping[str, str | int]
    # t_start/t_stop are read from the injected Clock by the source itself (never from `time`), same run_id as the engine
@dataclass(frozen=True) class Window:  samples: tuple[int, ...]; baseline_n: int; rate_hz: int
@dataclass(frozen=True) class Prediction: label: Label; score_fixed: int   # score scaled 1e18
@dataclass(frozen=True) class PredictorInput: window: Window; model: FrozenModel

# core/ports.py
class SignalSource(Protocol):
    provenance: Provenance
    async def open(self) -> SourceInfo: ...
    async def acquire(self, spec: CaptureSpec) -> RawCapture: ...      # raises DeviceError(kind)
    async def close(self) -> None: ...
class Predictor(Protocol):
    def predict(self, inp: PredictorInput) -> Prediction: ...          # pure
class OutcomeGenerator(Protocol):
    def draw(self) -> SealedOutcome: ...                                # unpersisted, redacted repr
class Clock(Protocol):
    kind: Literal["system", "virtual"]
    run_id: str
    def utc_iso(self) -> str: ...
    def mono_ns(self) -> int: ...
    async def sleep(self, seconds: float) -> None: ...
class FaultInjector(Protocol):
    def point(self, name: str) -> None: ...                             # no-op in production
```
`SealedOutcome` wraps the RED/BLACK value; `__repr__/__str__/__format__` return `<sealed>`; only `storage.vault` can unwrap it. This makes accidental logging of an unrevealed outcome impossible by construction (also covered by tests).

### 2.4 Roles and composition
`bootstrap.build_lab(config)` wires: `SqliteStore`, `Esp32Source` or `SimulatedSource`, `CsprngGenerator`, `SystemClock`, `NoFaults`, `TrialEngine`. There is **no** `build_showcase` runtime composition: the Showcase is static. `lab` refuses to start on a DB with `meta.db_kind != 'research'`.

---

## 3. Core domain

### 3.1 Canonical JSON ("IL-CJSON v1") and hashing — identical in Python and TypeScript
Both languages use a **hand-written encoder that follows this specification**; the standard-library encoders (`json.dumps`, `JSON.stringify`) differ in Unicode, DEL (U+007F) and key-ordering behavior and are **never used to produce hashed bytes**.
1. **Values:** object, array, string, integer, boolean, null. **Floats are forbidden** (any non-integer, exponent form, NaN/Infinity, `-0`). Integers lie in [−(2^53−1), 2^53−1] and are written in plain decimal (no `+`, no leading zeros). Larger quantities (scores, weights) are decimal **strings**.
2. **Keys:** ASCII printable only (0x20–0x7E); sorted by UTF-16 code-unit order (identical to byte order for ASCII). The encoder rejects any other key.
3. **Strings** (sequences of UTF-16 code units; lone surrogates are rejected). The output is **pure ASCII**: `"` → `\"`, `\` → `\\`; U+0008 → `\b`, U+0009 → `\t`, U+000A → `\n`, U+000C → `\f`, U+000D → `\r`; every other code unit below 0x20 **and every code unit ≥ 0x7F** (including DEL, U+2028/2029 and both halves of a surrogate pair for astral characters) is written as `\u` plus four **lowercase** hex digits; `/` is not escaped; all other printable ASCII is literal. (Example: U+1F600 → `\ud83d\ude00`.)
4. **Layout:** no whitespace, separators `,` and `:`, no trailing newline; the result is ASCII bytes.
5. **Hash:** `H(value) = sha256_hex(canonical(value))` (lowercase hex). Raw payloads use `sha256_hex(bytes)`.
6. **Verification rule:** for every stored canonical text a verifier checks `canonical(parse(text)) == text` (this also catches duplicate keys and formatting tricks).
7. Python: `core/canonical.py` (iterates UTF-16 code units via `str.encode("utf-16-be")`); TypeScript: `shared/verify/canonical.ts` (iterates `charCodeAt`). No third-party canonicalization library.
8. **Shared golden vectors (mandatory):** `tests/golden/canonical_v1.json` holds `{name, input_json_text, canonical, sha256}` cases and rejection cases `{name, input_json_text, error: true}` covering: empty containers; nested key ordering; quote and backslash; every control character 0x00–0x1F; DEL; U+0080, U+00E9, U+2028, U+FFFF; astral U+1F600; mixed scripts; min/max safe integers; rejected `-0`, `1.0`, `1e3`, 2^53, lone surrogate `"\ud800"`, non-ASCII key, duplicate key text. Further shared vectors: `sha256_v1.json`, `chain_v1.json`, `commit_record_v1.json`, `fixed_math_v1.json`, `features_v1.json`, `model_score_v1.json`. **pytest and Vitest load the same files**; a CI meta-test fails if any vector file is not consumed by both suites. The Python reference generates the vectors once; changes require review.

**Acyclic hashing model.** Hashed records never contain their own event `seq`, event hash or chain hash. The dependency order is strictly: `record → record hash → event payload → event hash → chain hash → stored columns` (`events.*` and `<record table>.event_seq`).
- `event_hash = H({"seq","scope","session","trial","type","wall","mono","run","payload"})`, where `payload` contains the **record hashes** of records written in the same transaction.
- `chain_hash = sha256_hex(ascii(prev_chain_hash + ":" + event_hash))`, genesis `sha256_hex(ascii("il-chain:" + scope))`; `scope` is `"global"` (protocol, model, consent, run events) or a session id. Chains follow `seq` order within a scope.
- **Hiding:** commitment and outcome records carry random 128-bit salts, so their hashes (which appear in public event payloads) cannot be brute-forced into the label or the outcome. `PREDICTION_MADE` carries only the features and model hashes, never a hash of the label or score.

### 3.2 Clocks, virtual time and ordering
- `Clock` has `kind ∈ {system, virtual}`, `run_id`, `utc_iso()`, `mono_ns()` and `async sleep(seconds)`. The engine, the signal sources, the fake transport and the recovery code receive the **same Clock instance**; no other code reads `time`/`datetime` directly (lint rule).
- `SystemClock`: `run_id = uuid4().hex[:16]` at process start; `utc_iso()` UTC with millisecond precision and `Z`; `mono_ns()` = `time.monotonic_ns()`; `sleep` waits for real.
- `VirtualClock` (tests, `verify-demo`, accelerated simulation): keeps a virtual monotonic counter `m` (ns, starting at 0 for every run) and a UTC base (deliberately synthetic, `2000-01-01T00:00:00.000Z`). `mono_ns()` returns `m` and then advances it by a fixed `tick_ns` (default 1 ms), so every reading is strictly increasing and deterministic; `sleep(s)` advances `m` by `s` seconds **without real waiting**; `utc_iso() = utc_base + m`. `new_run()` simulates a restart or reboot: new `run_id`, `m` reset to 0, `utc_base` advanced by a configurable downtime.
- **Consistency rule:** every waiting step (ITI, capture window, settle delay, presentation delay) uses `clock.sleep`, and simulated sources advance the clock by exactly the simulated acquisition duration (§7). In accelerated runs, `t_start`/`t_stop`, event timestamps, ITI and latencies are therefore mutually consistent and equal to the simulated durations, while no real time elapses.
- `runs.clock_kind` is stored and exported; bundles with `virtual` runs are labelled "virtual time (accelerated simulation)" in the Showcase and are never presented as real timing.
- **Ordering** is by `events.seq` only. Latencies are computed solely from events with equal `run_id`; otherwise stored as `null` and the trial gets flag `timing_unavailable`. For `system` clocks a skew check (`|Δwall − Δmono| > 2 s` within a run) sets `clock_anomaly`; it cannot occur with `VirtualClock`.

### 3.3 Errors
`DeviceError(kind ∈ {unreachable, timeout, protocol, stale, short, malformed})`, `QualityGateFailure(reasons)`, `PersistenceError`, `IllegalTransition`, `PolicyViolation` (e.g., confirmatory without freeze), `SimulatedCrash(BaseException)` (test-only). Each maps to a defined trial outcome (see §4.5, §17.4).

---

## 4. Experiment engine

### 4.1 State machine (also enforced in SQLite)
```
CREATED → CAPTURING → CAPTURED → PREDICTED → COMMITTED → OUTCOME_GENERATED → REVEALED
CREATED|CAPTURING|CAPTURED|PREDICTED → VOID_PRE_COMMIT
COMMITTED → INTERRUPTED_POST_COMMIT
```
A table `legal_transitions(from_state,to_state)` is populated by the migration; trigger `trials_transition` aborts any `UPDATE trials SET state` not in the table. Terminal states have no outgoing rows.

### 4.2 Trial algorithm (one `TrialRunner.run_trial`)
Every row in the table is **one SQLite write transaction** (`BEGIN IMMEDIATE … COMMIT`, `synchronous=FULL`) that appends an event, writes the records of that step and updates the trial state **atomically** (§4.2.1–4.2.2). The runner reads the clock **before** opening each transaction and passes the sample (`utc`, `mono_ns`, `run_id`) in.
| Step | Action | Durable transaction contents |
|---|---|---|
| T0 | Policy checks (phase prerequisites, attempts cap, device lease, protocol locked, model bound) | — |
| T1 | Create trial; bind `model_id` (frozen for confirmatory; active candidate for training) | event `TRIAL_CREATED`; INSERT `trials` (CREATED) |
| T2 | **Mark CAPTURING durably, then touch the device** | event `CAPTURE_STARTED {nonce}`; UPDATE state → CAPTURING; COMMIT; **only after COMMIT returns** call `source.acquire(spec)` |
| T3 | **Persist the raw payload before any parsing or QC** | event `CAPTURE_COMPLETED {payload_sha256, n_bytes}`; INSERT `captures` (verbatim BLOB + metadata); UPDATE state → CAPTURED |
| T3b | Pure `parse` + `evaluate_qc` over the *stored* payload and metadata | event `QC_EVALUATED {verdict, qc_sha256}`; INSERT `capture_qc`. If verdict is fail, **in the same transaction**: event `TRIAL_VOIDED {qc_failed}`; UPDATE state → VOID_PRE_COMMIT |
| T4 | Features and prediction (pure) | event `PREDICTION_MADE {features_sha256, model_sha256}`; INSERT `features`, `predictions`; UPDATE state → PREDICTED |
| T5 | **Commit** | §4.2.2 |
| T6 | **Immediately** `sealed = generator.draw()`; `t_draw = clock.mono_ns()` | — (memory only) |
| T7 | Persist outcome | §4.2.2 |
| T8 | Reveal (on request; UI auto-requests after its presentation delay; manual for recovered trials) | §4.2.2 |
Device failures in T2 (exception or timeout) end in a transaction `TRIAL_VOIDED {device_error|timeout}` → VOID_PRE_COMMIT; any partially received bytes are still stored via T3 semantics when present. Between T5 returning and T6 there is no sleep, no `await` on external I/O and no logging of any outcome (the draw is a `SealedOutcome`). `FaultInjector.point(...)` sits after each durable step (`after_trial_created`, `after_capture_started`, `after_capture_stored`, `after_qc`, `after_prediction`, `before_commit`, `after_commit`, `after_draw`, `after_outcome_persisted`, `after_reveal`) and also **inside** T5/T7 between statements (`mid_commit_tx`, `mid_outcome_tx`) to prove rollback atomicity.

#### 4.2.1 `append_event` (always the first statement group of a transaction)
```
append_event(tx, scope, session_id, trial_id, type, payload, sample) -> seq:
    seq  = tx.scalar("SELECT COALESCE(MAX(seq),0)+1 FROM events")            # write lock held, so race-free and gapless
    prev = tx.scalar("SELECT chain_hash FROM events WHERE scope=? ORDER BY seq DESC LIMIT 1", scope) or genesis(scope)
    text = canonical(payload)                                                # payload already contains record hashes
    eh   = H({"seq":seq,"scope":scope,"session":session_id,"trial":trial_id,"type":type,
              "wall":sample.utc,"mono":sample.mono_ns,"run":sample.run_id,"payload":payload})
    ch   = sha256_hex(prev + ":" + eh)
    tx.exec("INSERT INTO events(seq,scope,session_id,trial_id,type,wall_utc,mono_ns,run_id,payload,event_hash,chain_hash)
             VALUES(?,?,?,?,?,?,?,?,?,?,?)", ...)
    return seq
```
The `events_seq_gapless` trigger aborts any insert whose `seq` is not `MAX(seq)+1`. Statement order inside every transaction is fixed: **event → record rows (with `event_seq`) → trial state UPDATE**, because the state trigger inspects the newest event of the trial and the record rows.

#### 4.2.2 Commit, outcome and reveal — exact sequences
```
T5 COMMIT                               (precondition read in-tx: state=PREDICTED; features + predictions rows exist)
  salt = 128-bit random hex
  rec  = {trial, session, label, score_fixed, payload_sha256, features_sha256, model_sha256, protocol_sha256, salt, run, t_wall, t_mono}
  rh   = H(rec)                                                         -- the commit hash; rec contains no seq/event hash
  BEGIN IMMEDIATE
    seq = append_event(..., "COMMITTED", {"commit_hash": rh})
    INSERT commitments(trial_id, event_seq=seq, commit_hash=rh, salt, record_json=canonical(rec))
    UPDATE trials SET state='COMMITTED' WHERE id=:trial AND state='PREDICTED'
  COMMIT                                                                -- fsync; then t_commit_returned = clock.mono_ns()

T6  sealed = generator.draw(); t_draw = clock.mono_ns()                 -- immediately, memory only

T7 OUTCOME
  salt2 = 128-bit random hex
  rec2  = {trial, value, salt: salt2, run, t_commit_returned_mono_ns, t_draw_mono_ns}
  rh2   = H(rec2)                                                       -- salted: reveals nothing about `value`
  BEGIN IMMEDIATE
    seq = append_event(..., "OUTCOME_GENERATED", {"outcome_record_hash": rh2, "commit_to_draw_ns": t_draw - t_commit_returned})
    INSERT outcomes(trial_id, event_seq=seq, value, salt=salt2, record_json=canonical(rec2), t_commit_returned_mono_ns, t_draw_mono_ns, run_id)
    UPDATE trials SET state='OUTCOME_GENERATED' WHERE id=:trial AND state='COMMITTED'
  COMMIT

T8 REVEAL                                                               -- idempotent: already REVEALED returns the stored result
  BEGIN IMMEDIATE
    (label, value) = vault.read(trial);  hit = (label == value);  recovered = (outcome.run_id != sample.run_id)
    rec3 = {trial, hit, recovered_reveal: recovered}; rh3 = H(rec3)
    seq = append_event(..., "TRIAL_REVEALED", {"reveal_hash": rh3, "hit": hit, "recovered_reveal": recovered})
    INSERT reveals(trial_id, event_seq=seq, hit, run_id)
    UPDATE trials SET state='REVEALED', recovered_reveal=:recovered WHERE id=:trial AND state='OUTCOME_GENERATED'
  COMMIT                                                                -- then return the outcome to the caller
```
**Why there is no circular dependency:** `rec`/`rec2`/`rec3` are fixed before any sequence number exists; `seq` is read under the write lock and used only in the event and in `event_seq` columns; the event payload references the record hash (never the other way round); the chain hash depends on the event hash only.
**Atomic ordering enforcement:** (i) one transaction per transition, so partial transitions roll back completely, including the event and chain link; (ii) `outcomes_requires_commitment` aborts unless `trials.state='COMMITTED'` and `NEW.event_seq > commitments.event_seq`; (iii) `trials_state_event` aborts a state change unless the newest event of the trial has the mapped type; (iv) `outcomes.trial_id` is a primary key, so a second outcome is impossible; (v) a crash between statements inside a transaction leaves no trace (SQLite rollback); a crash after COMMIT is handled by §4.4.

### 4.3 Post-commit failure handling (non-crash)
Any exception after T5 and before T7 completes (database error, generator error): the runner records event `TRIAL_INTERRUPTED(reason ∈ {outcome_persist_failed, rng_failure, engine_error})` (best-effort; if that write also fails, startup recovery records it), sets `INTERRUPTED_POST_COMMIT`, and **does not retry the draw**. The sealed draw is discarded.

### 4.4 Recovery (`engine/recovery.py`, runs at startup before any new trial)
1. Insert `runs` row, event `RUN_STARTED`.
2. For each trial in a non-terminal state (sorted by `created_seq`):
   - CREATED/CAPTURING/CAPTURED/PREDICTED → event `TRIAL_VOIDED(reason='crash')`, state VOID_PRE_COMMIT.
   - COMMITTED → event `TRIAL_INTERRUPTED(reason='crash')`, state INTERRUPTED_POST_COMMIT. **No generator is created or called in this module.**
   - OUTCOME_GENERATED → unchanged; marked pending in the UI ("reveal pending after restart"). When revealed later, `recovered_reveal = (outcome.run_id != reveal.run_id)` is derived and stored.
3. Sessions with `closed_seq IS NULL` stay open; the operator may resume (new run id) or close.
The recovery module's imports are checked by the architecture test; the runtime test passes a generator whose `draw()` fails the test and replays all crash scenarios.

### 4.5 Attempts, targets and interruption accounting
- An *attempt* = a trial row created in the session. Confirmatory: `target_revealed = 100`, `max_attempts = 130` ⟨P⟩, both from the locked protocol. Creating attempt 131 is refused; the session auto-closes at 100 revealed trials or 130 attempts.
- Counts per session: `revealed`, `void_pre_commit{reason}`, `interrupted_post_commit{reason}`, `recovered_reveal`.
- `interruption_rate = (interrupted_post_commit + void_pre_commit where reason ∈ {crash, engine_error}) / attempts` ⟨P⟩. Rate > 0.10 ⇒ `warnings += "interruption_rate_exceeds_threshold"`; reports and the Showcase show a mandatory disclosure block (no invalidation). QC/device voids are reported separately without threshold.
- Enumerations fixed in the protocol: `void_reasons = [qc_failed, device_error, timeout, crash, engine_error, operator_abort_pre_commit]`, `interruption_reasons = [crash, outcome_persist_failed, rng_failure, engine_error]`.
- The operator can abort a trial only before T5; a committed trial cannot be aborted.

### 4.6 Sessions and phases
| Phase | Provenance | Model | Notes |
|---|---|---|---|
| `validation` | esp32/simulated | none | Hardware validation, recordings, never used for training or confirmatory |
| `training` | esp32 (or simulated for demos) | `active_candidate` (initially constant baseline artifact) | Each trial stores its `model_id`; analyses are exploratory |
| `confirmatory` | **esp32 only** | the frozen model | Requires locked protocol + frozen model; no fitting |
| `demo` | simulated | candidate | Technical verification and Engineering content |
Session creation validates: protocol locked (except `validation`/`demo`), `participant` exists, and for confirmatory the model is frozen and belongs to the protocol.

### 4.7 Protocol lock and model freeze
- **Protocol file** (`protocol.json`, canonical JSON, kept in `data/protocols/` and exported with bundles) contains: `schema`, `hypothesis`, `mapping {0:RED,1:BLACK}`, `capture {rate_hz:50, window_s:6, baseline_s:2, analysis_s:4}` ⟨P⟩, `iti_s_min: 10` ⟨P⟩, `qc {...}` ⟨P⟩, `nonce {range:[1,254], min_fraction:0.9}` ⟨P⟩, `features {version:"v1"}` ⟨P⟩, `model {family:"linear-fixed", hyperparameter_grid, cv:"forward-chaining"}` ⟨P⟩, `tie_label` ⟨P⟩, `training_target_revealed:100`, `confirmatory {target_revealed:100, max_attempts:130, alpha:0.05, test:"exact-binomial-two-sided"}`, `interruption {warn_rate:0.10, void_reasons, interruption_reasons}`, `incomplete_policy:"descriptive_only_no_pvalue"`, `exclusion_rules`.
- `lock_protocol` (CLI/API): canonicalizes, stores `sha256`, writes event `PROTOCOL_LOCKED`, emits `protocol.lock.json` (hash + time) for the owner to commit to the public repo. A locked protocol is immutable (trigger). The first confirmatory trial binds `protocols.id`; creating a new protocol after that does not affect the existing confirmatory session. Status stays **draft** (editable) until locked; this design does not declare any ⟨P⟩ value final.
- `freeze_model(model_id)`: allowed only if the protocol is locked, the model is `candidate`, trained solely from closed `training` sessions with `created_seq` < freeze seq; sets `status='frozen'`, `frozen_seq`, `protocols.training_frozen=1`, event `MODEL_FROZEN`; training endpoints then return 409 for that protocol.

---

## 5. Data design

### 5.1 SQLite access
- File `data/research.db`; `PRAGMA journal_mode=WAL; synchronous=FULL; foreign_keys=ON; busy_timeout=5000`. Schema version in `meta`; `meta.db_kind='research'`. STRICT tables if SQLite ≥ 3.37 (checked at startup).
- One **writer connection** owned by a dedicated single-thread executor (`Db.write(fn)`), all transactions `BEGIN IMMEDIATE`; readers use separate read-only connections (`mode=ro`).
- Migrations: numbered SQL files applied in order; `scripts` run `il db migrate`. Downgrade is by restoring a backup.

### 5.2 Schema (condensed DDL)
```sql
meta(key PK, value)                                           -- schema_version, db_kind
runs(run_id PK, started_utc, software, clock_kind CHECK IN('system','virtual'))   -- software = git describe or 'unknown'
participants(pseudonym PK, created_utc, public_consent_utc NULL, consent_doc_sha256 NULL, consent_scope NULL)
protocols(id PK, version, json, sha256 UNIQUE, locked_seq NULL, hardware_validated, training_frozen)
models(id PK, family, status CHECK IN('candidate','frozen'), artifact_json, sha256 UNIQUE,
       protocol_id FK, created_seq, frozen_seq NULL)
settings(key PK, value)                                        -- active_candidate_model_id
sessions(id PK, kind CHECK IN('experiment','lab_recording'), phase, provenance, protocol_id FK NULL,
         model_id FK NULL, participant FK, run_id, started_seq, closed_seq NULL,
         target_revealed NULL, max_attempts NULL,
         CHECK(phase<>'confirmatory' OR provenance='esp32'),
         CHECK(phase<>'confirmatory' OR (model_id IS NOT NULL AND protocol_id IS NOT NULL)))
trials(id PK, session_id FK, idx, provenance, model_id FK, state, void_reason NULL,
       interruption_reason NULL, recovered_reveal DEFAULT 0, flags TEXT DEFAULT '[]', created_seq, UNIQUE(session_id, idx))
events(seq INTEGER PK,                    -- gapless: trigger requires NEW.seq = MAX(seq)+1; no AUTOINCREMENT
       scope,                             -- 'global' or a session id (chain scope)
       session_id NULL, trial_id NULL,    -- trial_id is NOT a foreign key (the event precedes the trial row on creation)
       type, wall_utc, mono_ns, run_id,
       payload TEXT,                      -- canonical JSON text (IL-CJSON v1)
       event_hash, chain_hash, UNIQUE(scope, chain_hash))
captures(trial_id PK FK, event_seq, payload BLOB, payload_sha256, n_bytes,           -- verbatim, complete TCP payload
         t_start_mono_ns, t_stop_mono_ns, run_id, nonce, prev_payload_sha256 NULL, source_meta_json)
capture_qc(trial_id PK FK, event_seq, parser_version, qc_version, n_total, n_window, malformed_count,
           effective_rate_milli, nonce_fraction_ppm, verdict CHECK IN('pass','fail'), reasons_json, qc_json)
features(trial_id PK FK, event_seq, vector_json, sha256)
predictions(trial_id PK FK, event_seq, label, score_fixed TEXT, model_id FK)         -- label hidden from clients until REVEALED
commitments(trial_id PK FK, event_seq, commit_hash, salt, record_json)
outcomes(trial_id PK FK, event_seq, value CHECK IN('RED','BLACK'), salt, record_json,
         t_commit_returned_mono_ns, t_draw_mono_ns, run_id)
reveals(trial_id PK FK, event_seq, hit INTEGER CHECK IN(0,1), run_id)
recordings(id PK, session_id FK, label, payload BLOB, payload_sha256, n_samples, qc_json, created_seq)
analysis_runs(id PK, scope, params_json, result_json, created_seq)
publications(id PK, bundle_id, bundle_sha256, session_ids, approved_by, approved_utc, checks_json)
```

### 5.3 Triggers and views
- `BEFORE UPDATE|DELETE` abort on: `events, captures, capture_qc, features, predictions, commitments, outcomes, reveals, recordings, analysis_runs, publications`; `DELETE` abort on all tables; `protocols` immutable once `locked_seq` set (only `training_frozen` may change); `models` immutable except `candidate→frozen`.
- **Ordering and atomicity triggers:** `events_seq_gapless` (`NEW.seq = COALESCE(MAX(seq),0)+1`); `trials_transition` (legal-transitions table); `trials_state_event` — a state change (or the INSERT of a CREATED trial) requires that the newest event of the trial has the type mapped in `state_event_map`: CREATED→`TRIAL_CREATED`, CAPTURING→`CAPTURE_STARTED`, CAPTURED→`CAPTURE_COMPLETED`, PREDICTED→`PREDICTION_MADE`, COMMITTED→`COMMITTED`, OUTCOME_GENERATED→`OUTCOME_GENERATED`, REVEALED→`TRIAL_REVEALED`, VOID_PRE_COMMIT→`TRIAL_VOIDED`, INTERRUPTED_POST_COMMIT→`TRIAL_INTERRUPTED` (`QC_EVALUATED` leaves the state at CAPTURED); `commitments_requires_prediction`; `outcomes_requires_commitment` (`trials.state='COMMITTED'` and `NEW.event_seq > commitments.event_seq`); `reveals_requires_outcome` (`state='OUTCOME_GENERATED'`); `capture_qc_requires_capture`.
- **Consistency triggers:** `trials_provenance` (equals session provenance); `trials_model_binding` (confirmatory trial `model_id` = session `model_id`); `sessions_confirmatory_prereq` (frozen model, locked protocol).
- Views: `v_revealed_trials` (join of trials, predictions, outcomes, reveals where `state='REVEALED'`) used by statistics, exports, playback; `v_trial_public` (no label, no outcome) used by participant/operator API.

### 5.4 Access layer
`storage/repos.py` exposes `TrialRepo`, `CaptureRepo`, `CommitRepo`, `SessionRepo`, `ModelRepo`, `ProtocolRepo` (no outcome or label methods), and `storage/vault.py` `OutcomeVault` with `store(trial, sealed, salt, t_commit_returned_ns, t_draw_ns)` and `reveal(trial)` (the only code that unwraps `SealedOutcome` and the only reader of `outcomes`/`predictions.label` outside `v_revealed_trials`). The architecture test lists the allowed importers of `vault`.

### 5.5 Lab artifacts and backups
`data/` tree: `research.db`, `protocols/`, `models/` (frozen JSON copies), `export/`, `backups/`, `denylist.txt`, `config` — all git-ignored. `il backup` uses `sqlite3.Connection.backup()` into `backups/research-<utc>.db`, then `PRAGMA integrity_check`, then copies to the configured external path (set later; backup still works locally without it and the UI warns when no external target is configured). A restore test is a CLI command `il backup verify`.

---

## 6. ESP32 adapter

### 6.1 Protocol facts used (unchanged firmware)
UDP `S` (reset+start), `E` (stop), `M:<n>` (marker, `uint8` via `atoi`), no replies; TCP: connect → whole buffer as `ms;value;marker\n` lines → close; 50 Hz nominal (20 ms); 600-sample buffer; 12-bit values; `ms` is nominal `i*20`; repeated `S` resets the buffer; stale buffer returned if `S` was lost.

### 6.2 Components
```python
class Esp32Config: host: str; udp_port=4210; tcp_port=12345; udp_repeats=3; udp_repeat_gap_s=0.03
                   settle_s=0.35; stop_margin_s=0.5; tcp_timeout_s=4.0; download_retries=2
class Esp32Transport(Protocol):             # real: sockets; tests: scripted fake
    async def send_udp(self, data: bytes) -> None
    async def fetch_tcp(self, timeout_s: float) -> bytes
class NonceAllocator: next() -> int in [1,254], != previous; remembers previous payload hash
class Esp32Source(SignalSource): provenance = "esp32"
```
Configuration (host/ports) comes from `IL_ESP32_HOST`, etc. in `.env.local`; nothing device-specific is committed.

### 6.3 `acquire(spec)` flow
1. `nonce = NonceAllocator.next()`; `t_start = clock.mono_ns()`.
2. Send `S` ×`udp_repeats` (gap 30 ms); then `M:<nonce>` ×`udp_repeats`. Start-time uncertainty ≤ `(repeats−1)*gap` is stored in `source_meta`.
3. Wait until `t_start + window_s + stop_margin_s` (monotonic), then send `E` ×`udp_repeats`; `t_stop = mono_ns()`.
4. Sleep `settle_s`; `payload = fetch_tcp()`; on failure retry the download up to `download_retries` (never resend `S`).
5. Return `RawCapture(payload, t_start, t_stop, run_id, source_meta{nonce, repeats, gap_ms})`.
Never download while recording; never send `S` for an already started capture beyond step 2.

### 6.4 Raw persistence, parsing and QC (aligned with R9)
Order of operations (T3/T3b in §4.2):
1. The **entire** TCP payload is persisted verbatim as a BLOB with `payload_sha256`, together with the capture metadata (`t_start_mono_ns`, `t_stop_mono_ns`, `run_id`, `nonce`, `prev_payload_sha256`, `source_meta`) — **before any parsing**.
2. `parse` and `evaluate_qc` run as **pure functions over the stored bytes and metadata**; their results go to the separate immutable table `capture_qc` (with `parser_version`, `qc_version`), so the verdict can be recomputed from a bundle at any time.
3. Only then does the trial continue (T4) or become `VOID_PRE_COMMIT`.
Nothing is derived destructively: extra samples (lost `E`), malformed lines and failed captures remain in the payload and are exported.
**Parser:** `parse(payload) → ParsedCapture(rows, malformed_count, nominal_ok)`; split on `\n`, ignore a final empty line; every other line must match `^\d+;\d+;\d+$` (otherwise it is *counted*, never silently dropped); `rows` are the valid lines in order; `nominal_ok` means `ms_i == 20·i`.
**Window rule (deterministic):** the window is the first `N` rows (`N = rate_hz × window_s`). Rows beyond `N` are ignored for features but remain in the payload and in `n_total`.
**Freshness and timing:** nonce fraction is computed over the **window rows**; `payload_sha256 ≠ prev_payload_sha256`; effective rate = `n_total / ((t_stop − t_start)/10^9)` must lie within tolerance; `t_start` and `t_stop` come from one `acquire` call with the same `run_id`, so the duration is always valid.

### 6.5 Quality gate ⟨P⟩
`n_total ≥ n_samples`, `≤ 600`; effective rate ∈ [0.9, 1.1]×nominal; values ∈ [0, 4095]; malformed ≤ 0; longest flat run ≤ 100 samples (2 s); saturation (value 0 or 4095) run ≤ 10; nonce fraction ≥ 0.9; payload differs from previous. Failure ⇒ `QualityGateFailure(reasons)` ⇒ trial VOID (`qc_failed`).

### 6.6 Self-test and Lab recordings
`self_test()` performs one short capture (≈ 1 s) and returns n_samples, effective rate, nonce fraction, QC verdict; stored as a `recordings` row with label `self_test`. Recording mode (validation sessions) captures multiple windows ≤ 11 s each and stores them in `recordings`. No chunked "live" streaming in MVP.

### 6.7 Testing without hardware
`FakeEsp32Transport` (in-process, deterministic) reproduces firmware semantics: buffer, `S` reset, `M` marker, `E` stop, TCP dump; fault flags: drop `S`/`E`/`M`, stale buffer, short buffer, corrupt lines, extra samples (lost `E`), timeout. A localhost UDP/TCP server variant is MVP-Should.

---

## 7. Simulated and replay sources
- `SimulatedSource` generates a payload **in the same text format** and passes it through the same persistence, parser and QC path (tonic drift + phasic bumps + noise, seeded by a seed that is independent of any outcome). **Time handling:** it uses the injected `Clock` only: `t_start = clock.mono_ns()`, then `await clock.sleep(window_s + stop_margin_s)` (instant on a `VirtualClock`, real waiting on a `SystemClock`), then `t_stop = clock.mono_ns()`; the payload contains exactly `n_total = floor((t_stop − t_start)·rate_hz)` rows with nominal `ms = 20·i`. Consequently accelerated and real-time simulations produce consistent timestamps, durations and effective rate (≈ nominal) with no special cases in the QC. There is no `realtime` flag: acceleration is a property of the Clock. It has no reference to the outcome store or generator. The fault plan supports the same faults as the fake transport.
- Provenance `simulated` is set by the source and copied to sessions/trials; banners and `CHECK` constraints prevent mixing.
- **Replay** is not a source: it is playback over stored/published timelines (§13.4). There is no code path that feeds a recorded window into the engine.

---

## 8. Signal, features and ML pipeline

### 8.1 Window and features v1 ⟨P⟩
Window: 300 integer samples (100 baseline + 200 analysis). All features use **integer arithmetic** with `SCALE = 10^6` and explicit `floordiv` (floor semantics defined in `core.fixed`, identical in TypeScript via BigInt):
| Feature | Definition (analysis segment `A`, baseline `B`) |
|---|---|
| `delta_mean` | mean(A) − mean(B) |
| `delta_late` | mean(last 50 samples of A) − mean(B) |
| `slope` | least-squares slope of A per second |
| `late_slope` | least-squares slope of last 50 samples per second |
| `std` | population standard deviation of A (`isqrt`) |
| `range` | max(A) − min(A) |
| `mean_abs_diff` | mean absolute first difference of A |
Vector stored as integers (fixed-point) in `features.vector_json`; `sha256` of its canonical JSON goes into the commitment.

### 8.2 Model artifact (JSON, `linear-fixed`)
```json
{"schema":1,"family":"linear-fixed","features":{"version":"v1","names":["delta_mean",...],"scale":"1000000"},
 "W":["123456","..."],"B":"-987654321","score_scale":"1000000000000000000",
 "tie_label":"RED","training":{"session_ids":[...],"n":100,"cv":{...},"hyperparameters":{...},"software":"..."}}
```
`score_fixed = Σ W_i · x_i + B` (Python ints / TS BigInt, exact); label = RED if `score_fixed > 0`, BLACK if `< 0`, `tie_label` if 0. P(RED) for display = `1/(1+exp(−score_fixed/10^18))`, never hashed. The artifact is canonical JSON; `sha256` identifies it. Family `constant` (W = 0, B = 0) serves as the baseline predictor for the early pilot.

### 8.3 Training (lab/train extra only)
1. Read labelled trials via `LabelledTrialsReader`: `v_revealed_trials` where `phase='training'`, session closed, `created_seq` < now; label `y = 1` if outcome RED.
2. Standardize (fit on training), `LogisticRegression` (L2) with `C` from the protocol grid ⟨P⟩ chosen by **forward-chaining** CV (≥ 3 folds, embargo of 1 trial); report log-loss and accuracy per fold.
3. Convert to fixed-point: `w'_i = w_i/σ_i`, `b' = b − Σ w_i μ_i/σ_i`; `W_i = round(w'_i·10^12)`, `B = round(b'·10^18)`; a **conversion check** requires label agreement between float and fixed-point models on all training rows (otherwise the artifact is rejected).
4. Save as `candidate` (artifact JSON + hash). `Training` never touches confirmatory sessions or frozen protocols (guard + tests). Expected performance on 100 trials is chance; the UI says so.

### 8.4 Inference, explanation, baselines
- `ai.inference.predict(window, model)`: features → integer score → label. Pure; depends on no storage.
- `explain(window, model)`: per-feature contribution `W_i·x_i/10^18`, sorted; sum + bias = score.
- Baselines (analysis time, from stored data): always-RED, always-BLACK, alternating, previous-outcome, training-majority.
- Determinism contract: same window + artifact ⇒ identical `score_fixed` on Windows, Linux and (Showcase score check) in the browser via BigInt. Feature extraction in the browser is MVP-Should with golden-vector parity tests.

---

## 9. Statistics and reports

- `stats.binom_two_sided_p(k, n)`: exact, integer arithmetic: `min(1, 2·Σ_{i≥max(k,n−k)} C(n,i) / 2^n)`.
- `stats.clopper_pearson(k, n, α)`: bisection on exact binomial tails (no SciPy needed; cross-checked against SciPy in dev tests).
- `power.rejection_threshold(n, α)` and `power.power(n, p)`: exact; for n = 100, α = 0.05 the rejection region is `k ≥ 61 or k ≤ 39`; power at p = 0.55/0.60/0.65 is computed (documented as ≈ 13 % / 46 % / 83 %) and shown with the mandatory insufficiency statement.
- `reports.build_report(scope, kind)`:
  - **Exploratory** (any phase, N ≥ 0): counts, hit rate + CI, baselines, void/interrupted/recovered counts, sensitivity bounds, labelled "exploratory; no inferential claim".
  - **Confirmatory**: frozen-model hit rate on `confirmatory` + `esp32`; if `revealed < target` ⇒ status `INCOMPLETE`, descriptive + CI only, `p_value = null`, `conclusion = null`; if complete ⇒ exact p-value and the two-level wording.
  - Common blocks: provenance, `interruption` block (rate, warning flag, reasons, predictions of interrupted trials, all-hit/all-miss bounds), `recovered_reveal` sensitivity (excluding flagged trials), RNG health (monobit, runs; informational), model identity and protocol hash.
- Reports are JSON (floats allowed; not hashed) stored in `analysis_runs`; the exporter embeds the Lab report, and `build-showcase` recomputes it from published records and fails on mismatch.

---

## 10. Lab API and security

### 10.1 Endpoints (FastAPI, Pydantic v2)
| Group | Endpoints |
|---|---|
| Meta | `GET /api/capabilities`, `GET /healthz` |
| Device (Laboratory) | `GET /api/lab/device`, `POST /api/lab/device/self-test`, `GET /api/lab/captures/recent` (windows + QC, never outcomes), `GET/POST /api/lab/recordings` |
| Protocol | `GET/POST /api/protocols`, `POST /api/protocols/{id}/lock` |
| Sessions | `POST /api/sessions`, `GET /api/sessions[/{id}]`, `POST /api/sessions/{id}/close`, `POST /api/sessions/{id}/run` (auto-run N trials with ITI), `POST /api/sessions/{id}/stop` |
| Trials | `POST /api/sessions/{id}/trials`, `GET /api/trials/{id}` (`TrialView`, no label/outcome), `POST /api/trials/{id}/abort` (pre-commit only), `POST /api/trials/{id}/reveal` (`RevealedTrialView`), `GET /api/sessions/{id}/stream` (SSE) |
| AI Studio | `GET /api/ai/features/{trial}`, `POST /api/ai/train`, `GET /api/ai/models[/{id}]`, `POST /api/ai/models/{id}/activate`, `POST /api/ai/models/{id}/freeze`, `GET /api/ai/explanation/{trial}` (revealed only), `GET /api/ai/baselines` |
| Research | `GET /api/research/sessions`, `GET /api/research/report`, `GET /api/research/trials`, `POST /api/research/export/check`, `POST /api/research/export/build`, `POST /api/research/export/approve`, `GET /api/research/verify` |
| Playback | `GET /api/playback/trials/{id}` (revealed trials, same timeline schema as the Showcase) |
| Consent | `GET/POST /api/participants`, `POST /api/participants/{p}/public-consent` |

### 10.2 Schemas that protect secrets
`TrialView` has no `prediction`, `outcome`, `hit` fields. `RevealedTrialView` is returned only by `reveal` and by revealed-trial listings. SSE `TrialEvent{seq,type,trial_id,state,wall_utc,public}` where `public` is allow-listed per event type (commit hash, void reason, latency after reveal); outcome and label are never present.

### 10.3 Security middleware
Bind `127.0.0.1`; `TrustedHostMiddleware` (`127.0.0.1`, `localhost` with port); **Origin check** on non-GET requests (reject foreign origins) plus required header `X-IL-Client: lab` (protects the local API against cross-site requests); no CORS; strict log formatter with allow-listed fields; OpenAPI docs enabled only in `lab`.

### 10.4 SSE
`/api/sessions/{id}/stream` streams events with `id: <seq>`; `Last-Event-ID` replays missed events from `events`; heartbeat every 15 s. The participant screen and operator console use the same stream.

---

## 11. Laboratory UI (lab build)

### 11.1 Routes and sections
| Section | Views |
|---|---|
| **Laboratory** | `Device` (status, self-test, lease), `Captures` (operator waveform viewer: last windows with baseline/analysis shading and QC verdicts), `Recordings` (validation recordings), **Demo Mode** (large layout for screen sharing the real ESP32: sample counter, last window, ceremony; no remote control) |
| **Experiment** | `Sessions` (create, protocol/freeze status), `Run` (operator console: start/stop/run N, trial table, interruption banners), `/participant` (fullscreen participant display), `Playback` (local sessions) |
| **AI Studio** | `Features`, `Models` (versions, status, metrics), `Train`, `Freeze`, `Explain`, `Baselines` |
| **Research** | `Reports` (exploratory/confirmatory), `Trials`, `Interruptions`, `Export` (select sessions → check → build → approve), `Verify` |

### 11.2 Participant display state machine (UI)
`IDLE → PREPARE ("relax", ITI countdown) → CAPTURE (neutral animation, no signal) → SEALED (prediction sealed ✓, commit hash, short) → OUTCOME_SEALED ("outcome generated and sealed, not yet visible") → REVEAL (RED/BLACK card with text + shape, prediction, hit/miss, both shown together) → IDLE`; error states: `VOID` ("trial not counted: reason"), `INTERRUPTED`. Presentation delays (e.g., 2 s before auto-reveal) are UI-only and not recorded as protocol time.

### 11.3 Stores and components
Pinia stores: `capabilities`, `session`, `trialStream` (SSE with resume), `models`, `reports`, `exportWizard`. Shared components: `WaveformChart` (canvas), `EvidenceTape`, `ProofPanel`, `ProvenanceChip`, `PhaseBadge`, `HashBadge`, `ModelExplainer`, `StatCard`, `IntervalPlot`, `PlaybackControls`, `InterruptionDisclosure`.

---

## 12. Approved Research Export

### 12.1 Pipeline
`select sessions (closed only) → closure check → allow-list serialize → compute file hashes + chain heads → publish-check → write data/export/<bundle_id>/ → approval (explicit, recorded) → owner opens a PR copying the folder to showcase-data/`.
- **Bundle hashing is acyclic** (§12.2): `manifest.json` lists every other file except `approval.json` with its sha256 and size, and contains neither an approval nor a `bundle_id`; `bundle_sha256 = sha256_hex(canonical(manifest))`; `bundle_id = "b-" + bundle_sha256[:12]` (the directory name); `approval.json` references `bundle_sha256` and is **not** covered by the manifest.
- Consent gate: every participant in the selected sessions must have `public_consent_utc` set (separate explicit public-disclosure consent) or export is blocked with a clear message. **Until consent is recorded, real data are never published**; simulated data may be exported as Engineering content.
- Pseudonyms only (`P-01`); the participant table never leaves the Lab.

### 12.2 Bundle v1 (files)
```
manifest.json     files{path:{sha256,size}} for EVERY file below except approval.json; counts; chain heads; protocol/model hashes;
                  sessions[]; consent_ref_sha256; data_license; limitations_text; clock_kinds; supersedes (bundle_sha256 | null);
                  schema_version; software commit.   (no approval, no bundle_id, no bundle hash)
protocol.json, models/<id>.json, sessions.jsonl, trials.jsonl, events.jsonl, chain.json,
captures/<trial>.raw (verbatim payload), captures.jsonl (metadata), capture_qc.jsonl, features.jsonl, predictions.jsonl,
commitments.jsonl, outcomes.jsonl, reveals.jsonl, recordings/*.json, analysis/report.json
approval.json     {bundle_sha256, approved_by, approved_utc, scope}              (outside the manifest's file list)
```
Allow-list per record type is defined in `bundle/schema.py` (e.g., `sessions`: id, phase, provenance, protocol, model, pseudonym, started/closed seq, targets; **no** run host data; `runs`: run id, UTC, clock kind, software only). Original `seq` and UTC are retained.
**Hash relations (acyclic):** file hashes → `manifest.files` → `bundle_sha256 = sha256_hex(canonical(manifest))` → `bundle_id` (directory name) and `approval.bundle_sha256`. **Verification:** (1) the directory listing must equal `manifest.files ∪ {manifest.json, approval.json}`; (2) every listed file hashes to its recorded value; (3) the recomputed `bundle_sha256` must equal the directory name and the approval's value; (4) event/chain/record checks of §3.1 run over the files. The approval states only that the owner approved that hash; it adds no integrity beyond it. `supersedes` references the earlier bundle's `bundle_sha256`.

### 12.3 `publish-check` (Lab CLI and CI)
Schema/allow-list conformance; recomputation of event hashes and chains; ordering invariants (`capture_completed < prediction < commitment < outcome < reveal`); provenance rules (no simulated in the real set, `confirmatory ⇒ esp32`); completeness (all trials of each session, no open session, counts equal manifest); prediction re-run from window + model; report recomputation equals stored report; consent reference present; **deny-string scan**: built-in patterns (private IPv4 ranges, `*.local` host names, MAC patterns, keywords such as "password"/"ssid") plus the local `data/denylist.txt` (and a CI-secret list in CI). Any finding blocks export; findings print only file and rule, never the matched secret.

### 12.4 Firmware copy (D-9)
`hardware/firmware/` will contain a sanitized copy created as a **new file** (not by copying the original): credentials replaced by placeholders, header comment "Pre-existing code written before the Kiroween 2026 submission period; included for hardware reproducibility", plus `README.md` and a manual review checklist (no network name/password, no private addresses, rights to distribute confirmed by the owner). The scan tool runs on it in the hook and CI. It is created only after the owner's manual confirmation (listed in `docs/OPEN_ISSUES.md`).

---

## 13. Public Showcase

### 13.1 Build chain
`il build-showcase --bundles showcase-data --out frontend/public/data` then `npm run build:showcase` ⇒ `dist/` (static). The Python step: verifies every bundle (same checks as `publish-check`), recomputes statistics, and emits:
```
data/catalog.json                          bundles (bundle_sha256), sessions, summary counts, provenance, supersession, sha256 of files.json
data/files.json                            sha256 + size of every OTHER emitted data file (never of itself or of catalog.json)
data/<bundle>/manifest.json, approval.json, protocol.json     verbatim copies of the bundle files
data/<bundle>/models/<id>.json
data/<bundle>/sessions/<s>/session.json, chain.json
data/<bundle>/sessions/<s>/trials/<nnn>.json     TrialTimeline (see 13.3)
data/<bundle>/sessions/<s>/raw/<nnn>.txt         verbatim payload
data/<bundle>/research/{stats,baselines,power,interruptions}.json
data/<bundle>/recordings/<id>.json
data/<bundle>/verification/build-report.json     Python verifier output, per Proof category
downloads/<bundle>.zip + .sha256
healthz
```
Estimated size for 200 trials: a few MB.

### 13.2 Data client and integrity checks
Same-origin `fetch` of `/data/...`; every file is hashed with WebCrypto and compared to `files.json` (`catalog.json` pins the hash of `files.json`; `files.json` lists every other data file and never itself or the catalog, so the layering is acyclic; mismatch ⇒ error page, nothing is rendered from that file). The bundle's own `manifest.json` chain (§12.2) is verified in the browser as well for the verbatim copies. This detects corruption or accidental changes in transit; it does not defend against a malicious host (documented in the Proof Panel). WebCrypto requires a secure context (HTTPS or `localhost`); the offline fallback is served from `localhost`.

### 13.3 `TrialTimeline` JSON (and the playback engine)
```
trial{id,idx,state,flags}, session{...}, provenance, recorded_on,
events[{seq,type,wall_utc,mono_ns,run_id,label,public}], 
signal{rate_hz, samples[], baseline_n}, features{vector_fixed, names},
explanation{contributions[]}, model{id,sha256}, commitment{record, hash},
prediction{label, score_fixed}, outcome_record{value, t_draw_mono_ns, latency_ns|null},
reveal{hit, wall_utc, recovered_reveal}, proof{categories[...]}
```
`playback` (Python builds it; TS consumes it): the TS engine maps recorded events to a **display schedule** `[{step, original:{seq,wall_utc}, play_ms}]` with fixed durations (capture waveform build 6 s at 1×, sealed screen 1.5 s, outcome-sealed screen 1.5 s with the recorded latency shown next to a "slow motion — not to scale" label, ITI skipped with an explicit "skipped" mark). `viewAt(timeline, playhead_ms, speed)` is a pure function; state is `LOADED/PLAYING/PAUSED/REVEAL_GATE/REVEALED_HISTORICAL/COMPLETE`. Two clocks are always displayed: **record time** (UTC + seq from the record) and **playback time**. The prediction label and outcome appear only after the user activates "Show recorded outcome" (the gate) — a presentation choice. No randomness is used in `src/shared/playback` (ESLint rule forbids `Math.random` and `crypto.getRandomValues`).

### 13.4 Proof Panel
Five sections, each with its own status and limit (no combined "verified" badge):
1. **Consistency of recorded events** — computed in the browser from `events`: seq strictly increasing, state sequence valid, `commitment.seq < outcome.seq < reveal.seq`; sentence "According to the record, the prediction was committed at seq N and the outcome was generated at seq N+1, x ms later" (x from same-run monotonic times, else "timing unavailable").
2. **Detection of modifications** — after the reveal gate: commit hash recomputed (WebCrypto) from the opened record; payload hash from `raw/`; per-file hashes; chain from genesis to the trial's events. Note: meaningful against changes after a reference head was obtained independently.
3. **Reproducibility** — score recomputed in the browser from stored fixed-point features and the model artifact (BigInt); build-time Python results for feature extraction, prediction re-run and statistics; command line for offline `il verify-bundle`. (Browser feature extraction and statistics: MVP-Should.)
4. **Independent evidence, where available** — lists only what exists (third-party-recorded publication times of hashes such as repository tags, hardware video link). States that these do not show the order of events inside a trial.
5. **Limitations of operator-controlled evidence** — fixed text.

### 13.5 Pages
| Page | Content |
|---|---|
| **About** | Question, "recorded evidence, visitors cannot take part", how to read results, honest-claims text |
| **Laboratory** | Recorded real waveforms and acquisition parameters, QC outcomes, device/acquisition metadata (generic) |
| **Experiment** | Session catalog (phase, N, dates, provenance, interruption counts), trial picker (neutral cells), **Evidence Tape playback + Proof Panel** |
| **AI Studio** | Model versions/status, features, coefficients, per-trial explanation, training/validation results, baseline comparison |
| **Research** | Per-session statistics (confirmatory/exploratory labelled), CI plots, power statement, interruption disclosure, downloads |
| **Verify** | How to run technical verification; CI report snapshot link (optional) |
| (optional) **Engineering** | Pre-recorded simulated bundles with a distinct, unmistakable treatment; no hit-rate statistics |
Navigation uses hash routing so the build is host-agnostic.

### 13.6 Design system ("modern research laboratory")
Tokens in `src/shared/design/tokens.css`: neutral graphite/paper themes; one cool accent (teal); semantic roles for RED (with diamond) and BLACK (with square) always accompanied by text; type scale with a self-hosted humanist sans and a mono face (open licenses, no CDN); 4-pt spacing grid; elevation by border/shade not shadow; motion tokens (150–400 ms) with `prefers-reduced-motion` fallback; chart style (thin lines, shaded segments, tabular numerals). Evidence Tape layout: three horizontal tracks (Signal · Protocol · Proof) with a shared playhead.

---

## 14. Technical verification workflow

- `scripts/verify.(ps1|sh)`: create venv, install pinned `dev` deps, run `pytest -m "not slow"`, `il verify-demo`, `il verify-bundle showcase-data/*` (if present), print summary table of check ids (`CHK-ORD-*`, `CHK-PRED-*`, `CHK-REG-*`, `CHK-REC-*`, `CHK-STAT-*`, `CHK-SEP-*`), write `verification-output/technical-verification-report.{json,html}` whose header reads **TECHNICAL VERIFICATION — SIMULATED DATA — NOT A PHYSIOLOGICAL EXPERIMENT**.
- `verify-demo`: temp dir; sets `IL_ALLOW_FAULTS=1`; protocol with small targets (training 20, confirmatory 20, attempts 26); `SimulatedSource` on a `VirtualClock` (§3.2, §7: no real waiting, consistent timestamps; `new_run()` simulates restarts) with scripted faults; crash scenarios via `FaultInjector` (in-process `SimulatedCrash`) and a few subprocess `os._exit` kills at `after_commit` and `after_draw` to exercise real durability; recovery; train/freeze; confirmatory; export (provenance `simulated`); `verify-bundle`; hit-rate significance is **not** computed for simulated data.
- `FaultInjector` is a no-op in production; `IL_ALLOW_FAULTS` is rejected unless provenance is simulated; the Showcase contains no engine.

---

## 15. Windows development environment

- Python 3.12, venv in `backend/.venv`; `pip install -e backend[dev]` (lab: `[lab]`; training: `[train]`). Lock files via `pip-compile` (pip-tools) in `backend/requirements/`. Node 22, `npm ci` in `frontend/`.
- Scripts: `scripts/dev.ps1` (backend `uvicorn` on 127.0.0.1:8765 + Vite on 5173 proxying `/api`), `test.ps1`, `lint.ps1`, `build.ps1`, `verify.ps1`, `showcase-local.ps1` (build-showcase + `vite preview` on localhost), `publish-check.ps1`, `backup.ps1`.
- Config (`config.py`, Pydantic settings): `IL_DATA_DIR`, `IL_ESP32_HOST`, `IL_ESP32_UDP_PORT`, `IL_ESP32_TCP_PORT`, `IL_SOURCE` (`esp32|simulated`), `IL_BIND`, `IL_BACKUP_EXTERNAL_DIR`, `IL_ALLOW_FAULTS`; loaded from environment and git-ignored `.env.local`; `.env.example` has placeholders only.
- Backend deps: fastapi, uvicorn, pydantic; `train`: scikit-learn, numpy; `dev`: pytest, pytest-asyncio, hypothesis, httpx, ruff, mypy, scipy (cross-check only). Frontend deps: vue, vue-router, pinia, vite, typescript, vitest, @vue/test-utils, fast-check, eslint, vue-tsc, a small canvas chart library. Exact versions pinned when the project is initialized.

---

## 16. Hetzner deployment and CI/CD

### 16.1 Showcase container
Multi-stage build: Node stage builds the showcase SPA with the generated `data/`; final stage `nginx-unprivileged` with `dist/`. Nginx configuration: `GET/HEAD` only (other methods ⇒ 405), `Content-Security-Policy: default-src 'self'; connect-src 'self'; img-src 'self' data:; frame-ancestors 'none'`, `X-Content-Type-Options`, `Referrer-Policy: no-referrer`, long immutable caching for hashed assets, short caching for `/data/catalog.json`, gzip, `/healthz`, request rate/connection limits generous enough not to impede judges. No cookies, no uploads.
Compose project `intuition-lab` (one service): `127.0.0.1:<port>:8080`, `read_only: true`, tmpfs for temp, no volumes, `cap_drop: [ALL]`, `security_opt: [no-new-privileges:true]`, `mem_limit ≈ 64m`, `cpus ≈ 0.25`, `pids_limit`, health check on `/healthz`, log rotation, `restart: unless-stopped`.

### 16.2 Edge integration (after inspection)
The existing edge proxy terminates TLS for the chosen hostname and proxies to `127.0.0.1:<port>`; one added server block/route, validated with the proxy's config test before reload; nothing else in other projects is touched. If the edge cannot be shared, fall back to a static directory in the existing web server or to a different mechanism decided after inspection (`docs/VPS_INSPECTION.md`).

### 16.3 CI (GitHub Actions)
| Workflow | Triggers/jobs |
|---|---|
| `ci.yml` | push/PR: forbidden-path + secret scan; ruff, mypy; pytest (Windows + Linux); frontend lint, vue-tsc, Vitest; `verify-demo`; architecture tests; `showcase-guard` |
| `bundle-verify.yml` | PR touching `showcase-data/`: schema, allow-list, hashes, chain, completeness, deny-strings (secret), stats recomputation, provenance |
| `release.yml` | tag `vX.Y.Z`: build-showcase, build image, smoke test (container up, pages/data load, a data file hash-checks, POST ⇒ 405, headers), push image, GitHub release with digest and bundle ids |
| `deploy.yml` | `workflow_dispatch` only; protected environment with required reviewer; SSH to the deploy user and run `deploy.sh <tag>` (fully manual execution of the same script is equally supported) |

### 16.4 Deploy, rollback, availability
`deploy.sh <tag>`: pull by digest → `docker compose up -d` → smoke checks → on failure restore previous digest; records `current`/`previous`. Rollback = redeploy previous digest (stateless). After submission only availability fixes; release-freeze tag; external uptime check; reminders for certificate, domain and VPS contract until at least Feb 28, 2027 (rules require access until Jan 29, 2027, 1:00 pm PT; re-verify).

### 16.5 Deployment prerequisites (do not block design)
Hostname/DNS control, results of the read-only VPS inspection (`docs/VPS_INSPECTION.md`), external backup medium path, registry choice (default: GitHub Container Registry), deploy user and SSH key setup.

---

## 17. Testing strategy

### 17.1 Layers
| Layer | Tools | Scope |
|---|---|---|
| Unit | pytest | canonical encoding, hashing, fixed-point math, parser, QC, features, model scoring, statistics, bundle schema |
| Property-based | Hypothesis (`ci` profile 100 examples; `deep` 1000) | listed in 17.2 |
| Integration | pytest + temp SQLite + `FakeEsp32Transport`/`SimulatedSource` | full trials, recovery, API, export/verify |
| Architecture | pytest + AST | import boundaries, vault importers, no `rng` in recovery, no floats in hashed records |
| Crash | in-process `SimulatedCrash` at all fault points + subprocess `os._exit` subset | recovery table (Req 4.6) |
| Golden vectors | `tests/golden/*.json` loaded by **both** pytest and Vitest (CI meta-test fails if a file is not consumed by both) | IL-CJSON v1 incl. Unicode/DEL/astral/rejections, SHA-256, chain, commit record, fixed-point math, features v1, model score |
| Frontend | Vitest, @vue/test-utils, fast-check | playback engine, verifiers, stores, components |
| Showcase guard | script/pytest | dist scan (no `IL_LAB_ONLY`), same-origin GET only, headers, 405 on non-GET |
| E2E (Should) | Playwright | Showcase playback flow; Lab participant screen against simulated source |
| Statistical (slow) | pytest `-m slow` | false-positive rate ≤ α under simulated H0; CI coverage; RNG canaries |

### 17.2 Key properties (Hypothesis)
1. **State machine** (`RuleBasedStateMachine` driving the engine with the simulated source): rules `start_trial`, `advance`, `crash_and_restart`, `reveal`, `abort`; invariants — each trial in exactly one state, terminal states never change, `outcomes ⊆ commitments` with smaller seq, no outcome row for void/interrupted trials created by recovery, counts add up, attempts ≤ cap.
2. **Ordering**: for any command/fault sequence, revealed trials satisfy `capture_completed < prediction < commitment < outcome < reveal`.
3. **Clock independence**: arbitrary wall-clock jumps and run-id changes never change ordering decisions; cross-run durations are never computed.
4. **Recovery**: for each fault point, the post-restart state equals the policy table and the poisoned generator is never called.
5. **Confidentiality**: for every state and route, no outcome/label appears in any body, header, SSE frame or log line (also via `SealedOutcome` repr tests).
6. **Canonical encoding**: for generated values (including arbitrary Unicode strings) the output is pure ASCII, parse-then-encode is the identity, key order is independent of insertion order, floats/non-ASCII keys/lone surrogates are rejected; Python and TypeScript agree on all golden vectors.
7. **Parser**: generated payloads round-trip; malformed lines are always counted.
8. **Predictor isolation**: predictions are independent of the contents of the outcome table (poisoned table test).
9. **Statistics**: exact p-values equal reference; CI contains the true p at the nominal rate (slow); monotonic in hits.
10. **Playback**: state depends only on `(timeline, playhead)`; scrubbing never reorders; no outcome before the gate; no network write.
11. **Bundle**: any single-field tamper of a bundle (including `manifest.json`, `approval.json`, an extra or missing file) is detected by `verify-bundle`; allow-list export never contains denied fields (generated records with injected forbidden strings); `bundle_sha256` depends only on the manifest and is stable under re-export of identical data.
12. **Transactions**: for any fault injected between statements of T1–T8 the database state equals either the pre- or the post-transaction state (never partial); `events.seq` stays gapless; the chain verifies after every restart.
13. **Persistence before parsing**: for generated payloads (valid, malformed, extra rows, empty) the stored BLOB equals the received bytes, `capture_qc` is reproducible from the stored bytes and metadata, and malformed lines are always counted.
14. **Virtual time**: under `VirtualClock`, event `mono_ns` values are strictly increasing within a run, recorded capture duration equals the simulated window plus margin, effective rate is within tolerance, ITI and latencies equal the simulated sleeps/ticks, and no real time elapses (test runtime bound).
15. **State–event consistency**: after any operation sequence, each trial's state equals the mapped type of its newest event (`state_event_map`), and CAPTURING is observable in the database before `acquire` is called (device-call spy).

### 17.3 Traceability (design ↔ requirements ↔ checks)
| Requirements | Design sections | Check ids |
|---|---|---|
| R1 | 2.2, 2.4, 13.1, 16.1 | CHK-SEP-*, showcase-guard |
| R2–R6 | 3, 4, 5.3, 5.4 | CHK-ORD-*, CHK-REC-*, CHK-REG-* |
| R7–R9 | 6 | CHK-DEV-* |
| R10 | 7, 5.3 | CHK-SEP-* |
| R11–R15 | 8, 9 | CHK-PRED-*, CHK-STAT-* |
| R16 | 10, 11 | API/UI tests |
| R17–R20 | 12, 3.1 | CHK-BND-* |
| R21–R25 | 13 | Vitest, showcase-guard |
| R26 | 14, 17 | `scripts/verify` |
| R27–R35 | 1.2, 12.4, 15, 16 | CI |
| R36–R37 | 6.6, 9 | integration |

### 17.4 Error handling matrix
| Situation | Behavior |
|---|---|
| Device unreachable/timeout before commit | VOID (`device_error`/`timeout`), disclosed, session continues |
| QC failure | VOID (`qc_failed`) |
| Illegal transition / policy violation | HTTP 409, state unchanged, event logged |
| DB write failure before T5 | VOID (`engine_error`) |
| DB/RNG failure after T5 | INTERRUPTED_POST_COMMIT, no retry of the draw |
| Process crash | Startup recovery per §4.4 |
| Export check failure | Export blocked; report lists rule ids only |
| Showcase file hash mismatch | Error page; no data shown from that file |

---

## 18. Appendix A — Open items (non-blocking; also in `docs/OPEN_ISSUES.md`)
1. ⟨P⟩ scientific parameters (window, ITI, QC thresholds, nonce fraction, tie label, features v1, hyperparameter grid, attempts 130, warning rate 10 %) — final values locked only in the preregistration before the confirmatory phase, after hardware validation.
2. Hostname/subdomain, edge/Nginx integration, VPS inspection results.
3. External backup medium path.
4. Manual review of the sanitized firmware copy (credentials, distribution rights).
5. Public-disclosure consent record (participant) before any real data are published; consent document handling.
6. Eligibility and rule compliance checks performed by the owner; hardware-access requests handled by remote demonstration.
7. Wi-Fi password: the owner has decided not to rotate it; protection relies on exclusion rules and scans.
