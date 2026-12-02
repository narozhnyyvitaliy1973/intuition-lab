-- Intuition Lab research database, migration 001 (design section 5).
-- Ordering and immutability are enforced here, not only in application code.

CREATE TABLE meta (key TEXT PRIMARY KEY, value TEXT NOT NULL) STRICT;

CREATE TABLE runs (
    run_id      TEXT PRIMARY KEY,
    started_utc TEXT NOT NULL,
    software    TEXT NOT NULL,
    clock_kind  TEXT NOT NULL CHECK (clock_kind IN ('system', 'virtual'))
) STRICT;

CREATE TABLE participants (
    pseudonym           TEXT PRIMARY KEY,
    created_utc         TEXT NOT NULL,
    public_consent_utc  TEXT,
    consent_doc_sha256  TEXT,
    consent_scope       TEXT
) STRICT;

CREATE TABLE protocols (
    id                 TEXT PRIMARY KEY,
    version            TEXT NOT NULL,
    json               TEXT NOT NULL,
    sha256             TEXT NOT NULL UNIQUE,
    locked_seq         INTEGER,
    hardware_validated INTEGER NOT NULL DEFAULT 0 CHECK (hardware_validated IN (0, 1)),
    training_frozen    INTEGER NOT NULL DEFAULT 0 CHECK (training_frozen IN (0, 1))
) STRICT;

CREATE TABLE models (
    id            TEXT PRIMARY KEY,
    family        TEXT NOT NULL,
    status        TEXT NOT NULL CHECK (status IN ('candidate', 'frozen')),
    artifact_json TEXT NOT NULL,
    sha256        TEXT NOT NULL UNIQUE,
    protocol_id   TEXT REFERENCES protocols(id),
    created_seq   INTEGER NOT NULL,
    frozen_seq    INTEGER
) STRICT;

CREATE TABLE sessions (
    id              TEXT PRIMARY KEY,
    kind            TEXT NOT NULL CHECK (kind IN ('experiment', 'lab_recording')),
    phase           TEXT NOT NULL CHECK (phase IN ('training', 'confirmatory', 'validation', 'demo')),
    provenance      TEXT NOT NULL CHECK (provenance IN ('esp32', 'simulated')),
    protocol_id     TEXT REFERENCES protocols(id),
    model_id        TEXT REFERENCES models(id),
    participant     TEXT REFERENCES participants(pseudonym),
    run_id          TEXT NOT NULL REFERENCES runs(run_id),
    started_seq     INTEGER NOT NULL,
    closed_seq      INTEGER,
    target_revealed INTEGER,
    max_attempts    INTEGER,
    CHECK (phase <> 'confirmatory' OR provenance = 'esp32'),
    CHECK (phase <> 'confirmatory' OR (model_id IS NOT NULL AND protocol_id IS NOT NULL))
) STRICT;

CREATE TABLE legal_transitions (
    from_state TEXT NOT NULL,
    to_state   TEXT NOT NULL,
    PRIMARY KEY (from_state, to_state)
) STRICT;
INSERT INTO legal_transitions VALUES
    ('CREATED', 'CAPTURING'), ('CAPTURING', 'CAPTURED'), ('CAPTURED', 'PREDICTED'),
    ('PREDICTED', 'COMMITTED'), ('COMMITTED', 'OUTCOME_GENERATED'),
    ('OUTCOME_GENERATED', 'REVEALED'),
    ('CREATED', 'VOID_PRE_COMMIT'), ('CAPTURING', 'VOID_PRE_COMMIT'),
    ('CAPTURED', 'VOID_PRE_COMMIT'), ('PREDICTED', 'VOID_PRE_COMMIT'),
    ('COMMITTED', 'INTERRUPTED_POST_COMMIT');

CREATE TABLE state_event_map (state TEXT PRIMARY KEY, event_type TEXT NOT NULL) STRICT;
INSERT INTO state_event_map VALUES
    ('CREATED', 'TRIAL_CREATED'), ('CAPTURING', 'CAPTURE_STARTED'),
    ('CAPTURED', 'CAPTURE_COMPLETED'), ('PREDICTED', 'PREDICTION_MADE'),
    ('COMMITTED', 'COMMITTED'), ('OUTCOME_GENERATED', 'OUTCOME_GENERATED'),
    ('REVEALED', 'TRIAL_REVEALED'), ('VOID_PRE_COMMIT', 'TRIAL_VOIDED'),
    ('INTERRUPTED_POST_COMMIT', 'TRIAL_INTERRUPTED');

-- Gapless global event log. trial_id is intentionally not a foreign key: TRIAL_CREATED is
-- written before the trial row in the same transaction.
CREATE TABLE events (
    seq        INTEGER PRIMARY KEY,
    scope      TEXT NOT NULL,
    session_id TEXT,
    trial_id   TEXT,
    type       TEXT NOT NULL,
    wall_utc   TEXT NOT NULL,
    mono_ns    TEXT NOT NULL,
    run_id     TEXT NOT NULL,
    payload    TEXT NOT NULL,
    event_hash TEXT NOT NULL,
    chain_hash TEXT NOT NULL,
    UNIQUE (scope, chain_hash)
) STRICT;
CREATE INDEX events_trial ON events (trial_id, seq);
CREATE INDEX events_scope ON events (scope, seq);

CREATE TABLE trials (
    id                  TEXT PRIMARY KEY,
    session_id          TEXT NOT NULL REFERENCES sessions(id),
    idx                 INTEGER NOT NULL,
    provenance          TEXT NOT NULL,
    model_id            TEXT REFERENCES models(id),
    state               TEXT NOT NULL,
    void_reason         TEXT,
    interruption_reason TEXT,
    recovered_reveal    INTEGER NOT NULL DEFAULT 0 CHECK (recovered_reveal IN (0, 1)),
    flags               TEXT NOT NULL DEFAULT '[]',
    created_seq         INTEGER NOT NULL,
    UNIQUE (session_id, idx)
) STRICT;

CREATE TABLE captures (
    trial_id            TEXT PRIMARY KEY REFERENCES trials(id),
    event_seq           INTEGER NOT NULL,
    payload             BLOB NOT NULL,
    payload_sha256      TEXT NOT NULL,
    n_bytes             INTEGER NOT NULL,
    t_start_mono_ns     TEXT NOT NULL,
    t_stop_mono_ns      TEXT NOT NULL,
    run_id              TEXT NOT NULL,
    nonce               INTEGER,
    prev_payload_sha256 TEXT,
    source_meta_json    TEXT NOT NULL
) STRICT;

CREATE TABLE capture_qc (
    trial_id       TEXT PRIMARY KEY REFERENCES trials(id),
    event_seq      INTEGER NOT NULL,
    parser_version TEXT NOT NULL,
    qc_version     TEXT NOT NULL,
    verdict        TEXT NOT NULL CHECK (verdict IN ('pass', 'fail')),
    qc_json        TEXT NOT NULL
) STRICT;

CREATE TABLE features (
    trial_id    TEXT PRIMARY KEY REFERENCES trials(id),
    event_seq   INTEGER NOT NULL,
    vector_json TEXT NOT NULL,
    sha256      TEXT NOT NULL
) STRICT;

CREATE TABLE predictions (
    trial_id     TEXT PRIMARY KEY REFERENCES trials(id),
    event_seq    INTEGER NOT NULL,
    label        TEXT NOT NULL CHECK (label IN ('RED', 'BLACK')),
    score_fixed  TEXT NOT NULL,
    model_sha256 TEXT NOT NULL
) STRICT;

CREATE TABLE commitments (
    trial_id    TEXT PRIMARY KEY REFERENCES trials(id),
    event_seq   INTEGER NOT NULL,
    commit_hash TEXT NOT NULL,
    salt        TEXT NOT NULL,
    record_json TEXT NOT NULL
) STRICT;

CREATE TABLE outcomes (
    trial_id                  TEXT PRIMARY KEY REFERENCES trials(id),
    event_seq                 INTEGER NOT NULL,
    value                     TEXT NOT NULL CHECK (value IN ('RED', 'BLACK')),
    salt                      TEXT NOT NULL,
    record_json               TEXT NOT NULL,
    t_commit_returned_mono_ns TEXT NOT NULL,
    t_draw_mono_ns            TEXT NOT NULL,
    run_id                    TEXT NOT NULL
) STRICT;

CREATE TABLE reveals (
    trial_id  TEXT PRIMARY KEY REFERENCES trials(id),
    event_seq INTEGER NOT NULL,
    hit       INTEGER NOT NULL CHECK (hit IN (0, 1)),
    run_id    TEXT NOT NULL
) STRICT;

-- ---------------------------------------------------------------------------------------
-- Event log: gapless, append-only
-- ---------------------------------------------------------------------------------------
CREATE TRIGGER events_seq_gapless BEFORE INSERT ON events
WHEN NEW.seq <> (SELECT COALESCE(MAX(seq), 0) + 1 FROM events)
BEGIN SELECT RAISE(ABORT, 'events.seq must be gapless'); END;

CREATE TRIGGER events_no_update BEFORE UPDATE ON events
BEGIN SELECT RAISE(ABORT, 'events are append-only'); END;

-- ---------------------------------------------------------------------------------------
-- Append-only record tables
-- ---------------------------------------------------------------------------------------
CREATE TRIGGER captures_no_update BEFORE UPDATE ON captures
BEGIN SELECT RAISE(ABORT, 'captures are immutable'); END;
CREATE TRIGGER capture_qc_no_update BEFORE UPDATE ON capture_qc
BEGIN SELECT RAISE(ABORT, 'capture_qc is immutable'); END;
CREATE TRIGGER features_no_update BEFORE UPDATE ON features
BEGIN SELECT RAISE(ABORT, 'features are immutable'); END;
CREATE TRIGGER predictions_no_update BEFORE UPDATE ON predictions
BEGIN SELECT RAISE(ABORT, 'predictions are immutable'); END;
CREATE TRIGGER commitments_no_update BEFORE UPDATE ON commitments
BEGIN SELECT RAISE(ABORT, 'commitments are immutable'); END;
CREATE TRIGGER outcomes_no_update BEFORE UPDATE ON outcomes
BEGIN SELECT RAISE(ABORT, 'outcomes are immutable'); END;
CREATE TRIGGER reveals_no_update BEFORE UPDATE ON reveals
BEGIN SELECT RAISE(ABORT, 'reveals are immutable'); END;
CREATE TRIGGER runs_no_update BEFORE UPDATE ON runs
BEGIN SELECT RAISE(ABORT, 'runs are immutable'); END;

CREATE TRIGGER events_no_delete BEFORE DELETE ON events BEGIN SELECT RAISE(ABORT, 'no delete'); END;
CREATE TRIGGER trials_no_delete BEFORE DELETE ON trials BEGIN SELECT RAISE(ABORT, 'no delete'); END;
CREATE TRIGGER sessions_no_delete BEFORE DELETE ON sessions BEGIN SELECT RAISE(ABORT, 'no delete'); END;
CREATE TRIGGER captures_no_delete BEFORE DELETE ON captures BEGIN SELECT RAISE(ABORT, 'no delete'); END;
CREATE TRIGGER capture_qc_no_delete BEFORE DELETE ON capture_qc BEGIN SELECT RAISE(ABORT, 'no delete'); END;
CREATE TRIGGER features_no_delete BEFORE DELETE ON features BEGIN SELECT RAISE(ABORT, 'no delete'); END;
CREATE TRIGGER predictions_no_delete BEFORE DELETE ON predictions BEGIN SELECT RAISE(ABORT, 'no delete'); END;
CREATE TRIGGER commitments_no_delete BEFORE DELETE ON commitments BEGIN SELECT RAISE(ABORT, 'no delete'); END;
CREATE TRIGGER outcomes_no_delete BEFORE DELETE ON outcomes BEGIN SELECT RAISE(ABORT, 'no delete'); END;
CREATE TRIGGER reveals_no_delete BEFORE DELETE ON reveals BEGIN SELECT RAISE(ABORT, 'no delete'); END;
CREATE TRIGGER runs_no_delete BEFORE DELETE ON runs BEGIN SELECT RAISE(ABORT, 'no delete'); END;
CREATE TRIGGER protocols_no_delete BEFORE DELETE ON protocols BEGIN SELECT RAISE(ABORT, 'no delete'); END;
CREATE TRIGGER models_no_delete BEFORE DELETE ON models BEGIN SELECT RAISE(ABORT, 'no delete'); END;
CREATE TRIGGER participants_no_delete BEFORE DELETE ON participants BEGIN SELECT RAISE(ABORT, 'no delete'); END;

CREATE TRIGGER protocols_locked BEFORE UPDATE ON protocols
WHEN OLD.locked_seq IS NOT NULL AND (
    NEW.json IS NOT OLD.json OR NEW.sha256 IS NOT OLD.sha256 OR NEW.version IS NOT OLD.version
    OR NEW.locked_seq IS NOT OLD.locked_seq OR NEW.hardware_validated IS NOT OLD.hardware_validated
    OR (OLD.training_frozen = 1 AND NEW.training_frozen = 0))
BEGIN SELECT RAISE(ABORT, 'locked protocol is immutable'); END;

CREATE TRIGGER models_frozen BEFORE UPDATE ON models
WHEN OLD.status = 'frozen'
    OR NEW.artifact_json IS NOT OLD.artifact_json OR NEW.sha256 IS NOT OLD.sha256
    OR NEW.family IS NOT OLD.family OR NEW.status NOT IN ('candidate', 'frozen')
BEGIN SELECT RAISE(ABORT, 'models change only from candidate to frozen'); END;

CREATE TRIGGER sessions_update_limited BEFORE UPDATE ON sessions
WHEN NEW.id IS NOT OLD.id OR NEW.phase IS NOT OLD.phase OR NEW.provenance IS NOT OLD.provenance
    OR NEW.protocol_id IS NOT OLD.protocol_id OR NEW.model_id IS NOT OLD.model_id
    OR NEW.started_seq IS NOT OLD.started_seq OR NEW.kind IS NOT OLD.kind
    OR (OLD.closed_seq IS NOT NULL)
BEGIN SELECT RAISE(ABORT, 'only closing an open session is allowed'); END;

-- ---------------------------------------------------------------------------------------
-- Trials: creation, transitions, state-event consistency
-- ---------------------------------------------------------------------------------------
CREATE TRIGGER trials_insert BEFORE INSERT ON trials
WHEN NEW.state <> 'CREATED'
    OR (SELECT type FROM events WHERE trial_id = NEW.id ORDER BY seq DESC LIMIT 1)
       IS NOT 'TRIAL_CREATED'
    OR NEW.provenance IS NOT (SELECT provenance FROM sessions WHERE id = NEW.session_id)
    OR (SELECT closed_seq FROM sessions WHERE id = NEW.session_id) IS NOT NULL
    OR ((SELECT phase FROM sessions WHERE id = NEW.session_id) = 'confirmatory'
        AND NEW.model_id IS NOT (SELECT model_id FROM sessions WHERE id = NEW.session_id))
BEGIN SELECT RAISE(ABORT, 'invalid trial creation'); END;

CREATE TRIGGER trials_update_limited BEFORE UPDATE ON trials
WHEN NEW.id IS NOT OLD.id OR NEW.session_id IS NOT OLD.session_id OR NEW.idx IS NOT OLD.idx
    OR NEW.provenance IS NOT OLD.provenance OR NEW.model_id IS NOT OLD.model_id
    OR NEW.created_seq IS NOT OLD.created_seq
BEGIN SELECT RAISE(ABORT, 'trial identity is immutable'); END;

CREATE TRIGGER trials_transition BEFORE UPDATE OF state ON trials
WHEN NOT EXISTS (SELECT 1 FROM legal_transitions WHERE from_state = OLD.state AND to_state = NEW.state)
BEGIN SELECT RAISE(ABORT, 'illegal trial state transition'); END;

CREATE TRIGGER trials_state_event BEFORE UPDATE OF state ON trials
WHEN (SELECT type FROM events WHERE trial_id = NEW.id ORDER BY seq DESC LIMIT 1)
     IS NOT (SELECT event_type FROM state_event_map WHERE state = NEW.state)
BEGIN SELECT RAISE(ABORT, 'state change requires its event in the same transaction'); END;

CREATE TRIGGER trials_revealed_requires_reveal BEFORE UPDATE OF state ON trials
WHEN NEW.state = 'REVEALED' AND NOT EXISTS (SELECT 1 FROM reveals WHERE trial_id = NEW.id)
BEGIN SELECT RAISE(ABORT, 'REVEALED requires a reveal record'); END;

CREATE TRIGGER trials_outcome_state_requires_outcome BEFORE UPDATE OF state ON trials
WHEN NEW.state = 'OUTCOME_GENERATED' AND NOT EXISTS (SELECT 1 FROM outcomes WHERE trial_id = NEW.id)
BEGIN SELECT RAISE(ABORT, 'OUTCOME_GENERATED requires a stored outcome'); END;

CREATE TRIGGER trials_committed_requires_commitment BEFORE UPDATE OF state ON trials
WHEN NEW.state = 'COMMITTED' AND NOT EXISTS (SELECT 1 FROM commitments WHERE trial_id = NEW.id)
BEGIN SELECT RAISE(ABORT, 'COMMITTED requires a commitment'); END;

-- ---------------------------------------------------------------------------------------
-- Record preconditions (ordering enforced atomically)
-- ---------------------------------------------------------------------------------------
CREATE TRIGGER captures_requires_capturing BEFORE INSERT ON captures
WHEN (SELECT state FROM trials WHERE id = NEW.trial_id) IS NOT 'CAPTURING'
    OR NOT EXISTS (SELECT 1 FROM events WHERE seq = NEW.event_seq AND trial_id = NEW.trial_id
                   AND type = 'CAPTURE_COMPLETED')
BEGIN SELECT RAISE(ABORT, 'capture requires CAPTURING and its event'); END;

CREATE TRIGGER capture_qc_requires_capture BEFORE INSERT ON capture_qc
WHEN (SELECT state FROM trials WHERE id = NEW.trial_id) IS NOT 'CAPTURED'
    OR NOT EXISTS (SELECT 1 FROM captures WHERE trial_id = NEW.trial_id)
    OR NOT EXISTS (SELECT 1 FROM events WHERE seq = NEW.event_seq AND trial_id = NEW.trial_id
                   AND type = 'QC_EVALUATED')
BEGIN SELECT RAISE(ABORT, 'QC requires a stored capture'); END;

CREATE TRIGGER features_requires_qc_pass BEFORE INSERT ON features
WHEN (SELECT state FROM trials WHERE id = NEW.trial_id) IS NOT 'CAPTURED'
    OR (SELECT verdict FROM capture_qc WHERE trial_id = NEW.trial_id) IS NOT 'pass'
BEGIN SELECT RAISE(ABORT, 'features require a passed QC'); END;

CREATE TRIGGER predictions_requires_features BEFORE INSERT ON predictions
WHEN NOT EXISTS (SELECT 1 FROM features WHERE trial_id = NEW.trial_id)
    OR NOT EXISTS (SELECT 1 FROM events WHERE seq = NEW.event_seq AND trial_id = NEW.trial_id
                   AND type = 'PREDICTION_MADE')
BEGIN SELECT RAISE(ABORT, 'prediction requires features and its event'); END;

CREATE TRIGGER commitments_requires_prediction BEFORE INSERT ON commitments
WHEN (SELECT state FROM trials WHERE id = NEW.trial_id) IS NOT 'PREDICTED'
    OR NOT EXISTS (SELECT 1 FROM predictions WHERE trial_id = NEW.trial_id)
    OR NOT EXISTS (SELECT 1 FROM events WHERE seq = NEW.event_seq AND trial_id = NEW.trial_id
                   AND type = 'COMMITTED')
BEGIN SELECT RAISE(ABORT, 'commitment requires a prediction and its event'); END;

CREATE TRIGGER outcomes_requires_commitment BEFORE INSERT ON outcomes
WHEN (SELECT state FROM trials WHERE id = NEW.trial_id) IS NOT 'COMMITTED'
    OR NOT EXISTS (SELECT 1 FROM commitments WHERE trial_id = NEW.trial_id
                   AND event_seq < NEW.event_seq)
    OR NOT EXISTS (SELECT 1 FROM events WHERE seq = NEW.event_seq AND trial_id = NEW.trial_id
                   AND type = 'OUTCOME_GENERATED')
BEGIN SELECT RAISE(ABORT, 'outcome requires an earlier durable commitment'); END;

CREATE TRIGGER reveals_requires_outcome BEFORE INSERT ON reveals
WHEN (SELECT state FROM trials WHERE id = NEW.trial_id) IS NOT 'OUTCOME_GENERATED'
    OR NOT EXISTS (SELECT 1 FROM outcomes WHERE trial_id = NEW.trial_id
                   AND event_seq < NEW.event_seq)
    OR NOT EXISTS (SELECT 1 FROM events WHERE seq = NEW.event_seq AND trial_id = NEW.trial_id
                   AND type = 'TRIAL_REVEALED')
BEGIN SELECT RAISE(ABORT, 'reveal requires a stored outcome'); END;

-- ---------------------------------------------------------------------------------------
-- Views
-- ---------------------------------------------------------------------------------------
CREATE VIEW v_trial_public AS
SELECT t.id, t.session_id, t.idx, t.provenance, t.state, t.void_reason, t.interruption_reason,
       t.recovered_reveal, t.created_seq, c.commit_hash
FROM trials t LEFT JOIN commitments c ON c.trial_id = t.id;

CREATE VIEW v_revealed_trials AS
SELECT t.id, t.session_id, t.idx, t.provenance, s.phase, p.label, o.value AS outcome, r.hit,
       t.recovered_reveal, c.commit_hash
FROM trials t
JOIN sessions s ON s.id = t.session_id
JOIN predictions p ON p.trial_id = t.id
JOIN commitments c ON c.trial_id = t.id
JOIN outcomes o ON o.trial_id = t.id
JOIN reveals r ON r.trial_id = t.id
WHERE t.state = 'REVEALED';
