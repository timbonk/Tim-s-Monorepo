-- migrate:up

CREATE TABLE translation_sessions (
    id                      UUID PRIMARY KEY DEFAULT uuidv7(),
    session_id              TEXT NOT NULL,
    org_id                  UUID NOT NULL,
    team_id                 UUID NOT NULL,
    created_at              TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at              TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    finished_at             TIMESTAMPTZ,
    side_a_language              TEXT NOT NULL,
    side_b_language              TEXT NOT NULL,
    side_a_endpointing_ms        INTEGER NOT NULL,
    side_b_endpointing_ms        INTEGER NOT NULL,
    side_a_silence_delay_ms      INTEGER NOT NULL,
    side_b_silence_delay_ms      INTEGER NOT NULL,
    status                       SMALLINT NOT NULL,
    side_a_linked_conversation_id TEXT,
    side_b_linked_conversation_id TEXT,
    error_details           TEXT,
    UNIQUE (session_id, org_id)
);

CREATE TABLE translation_turns (
    translation_session_id  UUID NOT NULL,
    turn_index              INTEGER NOT NULL,
    side                    SMALLINT NOT NULL,
    started_at              TIMESTAMPTZ NOT NULL,
    source_text             TEXT,
    translated_text         TEXT,
    stt_model               TEXT NOT NULL,
    translation_model       TEXT NOT NULL,
    tts_model               TEXT NOT NULL,
    stt_duration_ms         INTEGER,
    translation_duration_ms INTEGER,
    tts_duration_ms         INTEGER,
    e2e_latency_ms          INTEGER,
    error                   TEXT,
    FOREIGN KEY (translation_session_id) REFERENCES translation_sessions(id) ON DELETE CASCADE,
    PRIMARY KEY (translation_session_id, turn_index)
);

CREATE INDEX idx_ts_team_created ON translation_sessions(team_id, created_at DESC);

-- migrate:down

DROP TABLE IF EXISTS translation_turns;
DROP TABLE IF EXISTS translation_sessions;
