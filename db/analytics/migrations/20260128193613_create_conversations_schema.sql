-- migrate:up

-- 1. conversations (core data, flattened voice/email fields)
CREATE TABLE conversations (
    id                          UUID PRIMARY KEY NOT NULL DEFAULT uuidv7(),
    conversation_id             TEXT NOT NULL,
    external_conversation_id    TEXT,
    org_id                      UUID NOT NULL,
    team_id                     UUID NOT NULL,
    created_at                  TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at                  TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    finished_at                  TIMESTAMPTZ,
    medium                      SMALLINT NOT NULL,
    channel                     SMALLINT NOT NULL,
    status                      SMALLINT NOT NULL,
    ticket_type                 TEXT,
    agent_id                    UUID NOT NULL,
    agent_template_id           UUID NOT NULL,
    agent_name                  TEXT NOT NULL,
    agent_version               INTEGER NOT NULL,
    experiment_id               TEXT,
    environment                 SMALLINT NOT NULL DEFAULT 0,
    billing_sku                 TEXT,
    error_details               TEXT,
    initialization_values       JSONB,
    from_number                 TEXT,
    to_number                   TEXT,
    email_from                  TEXT,
    email_to                    TEXT[],
    is_outbound                 BOOLEAN,
    language_code               TEXT,
    call_duration_ms            INTEGER,
    call_user_speaking_time_ms  INTEGER,
    call_agent_speaking_time_ms INTEGER,
    call_recording_url          TEXT,
    call_time_to_first_ai_turn_ms INTEGER,
    call_time_to_answer_ms      INTEGER,
    transfer_to                 TEXT,
    parent_conversation_id      TEXT,
    linked_conversation_ids     TEXT[],
    email_subject               TEXT,
    email_group                 TEXT,
    email_labels                TEXT[],
    UNIQUE (conversation_id, org_id)
);

-- 2. analyses (1:1 with conversations)
CREATE TABLE analyses (
    conversation_id             UUID PRIMARY KEY,
    org_id                      UUID NOT NULL,
    updated_at                  TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    intent                      TEXT,
    disposition_reason          TEXT,
    repeat_session              BOOLEAN,
    sentiment                   SMALLINT NOT NULL,
    sentiment_reasoning         TEXT[],
    resolution_status           SMALLINT NOT NULL,
    resolution_reasoning        TEXT[],
    summary                     TEXT,
    transfer_summary            TEXT,
    tags                        TEXT[],
    hallucination_severity      SMALLINT,
    hallucination_type          SMALLINT,
    hallucination_result        BOOLEAN,
    hallucination_reasoning     TEXT,
    csat                        INTEGER,
    dwr                         JSONB,
    FOREIGN KEY (conversation_id) REFERENCES conversations(id) ON DELETE CASCADE
);

-- 3. messages (1:N with conversations)
CREATE TABLE messages (
    conversation_id             UUID NOT NULL,
    org_id                      UUID NOT NULL,
    message_index               INTEGER NOT NULL,
    sent_at                     TIMESTAMPTZ NOT NULL,
    role                        SMALLINT NOT NULL,
    content                     TEXT,
    tool_calls                  JSONB,
    tool_call_id                TEXT,
    speech_id                   TEXT,
    duration_ms                 INTEGER,
    eou_delay_ms                INTEGER,
    llm_ttft_ms                 INTEGER,
    tts_ttfb_ms                 INTEGER,
    e2e_latency_ms              INTEGER,
    input_tokens                INTEGER,
    output_tokens               INTEGER,
    sources                     JSONB,
    variable_store              JSONB,
    email_message_id            TEXT,
    cc                          TEXT[],
    bcc                         TEXT[],
    FOREIGN KEY (conversation_id) REFERENCES conversations(id) ON DELETE CASCADE,
    PRIMARY KEY (conversation_id, message_index)
);

-- 4. custom_fields (1:N EAV pattern for conversation-level custom fields)
CREATE TABLE custom_fields (
    conversation_id             UUID NOT NULL,
    org_id                      UUID NOT NULL,
    field_name                   TEXT NOT NULL,
    string_val                  TEXT,
    number_val                  REAL,
    boolean_val                 BOOLEAN,
    json_val                    JSONB,
    FOREIGN KEY (conversation_id) REFERENCES conversations(id) ON DELETE CASCADE,
    PRIMARY KEY (conversation_id, field_name)
);

-- 5. message_custom_fields (1:N EAV pattern for message-level custom fields)
CREATE TABLE message_custom_fields (
    conversation_id             UUID NOT NULL,
    org_id                      UUID NOT NULL,
    message_index               INTEGER NOT NULL,
    field_name                   TEXT NOT NULL,
    string_val                  TEXT,
    number_val                  REAL,
    boolean_val                 BOOLEAN,
    json_val                    JSONB,
    FOREIGN KEY (conversation_id, message_index) REFERENCES messages(conversation_id, message_index) ON DELETE CASCADE,
    PRIMARY KEY (conversation_id, message_index, field_name)
);

-- 6. code_executions (1:N tool execution logs)
CREATE TABLE code_executions (
    conversation_id             UUID NOT NULL,
    org_id                      UUID NOT NULL,
    call_index                  INTEGER NOT NULL,
    message_index               INTEGER,
    executed_at                 TIMESTAMPTZ NOT NULL,
    tool_name                   TEXT NOT NULL,
    tool_type                   SMALLINT NOT NULL,
    status                      SMALLINT NOT NULL,
    duration_ms                 INTEGER NOT NULL,
    input                       JSONB,
    output                      JSONB,
    error                       TEXT,
    logs                        JSONB,
    FOREIGN KEY (conversation_id) REFERENCES conversations(id) ON DELETE CASCADE,
    PRIMARY KEY (conversation_id, call_index)
);

-- migrate:down

DROP TABLE IF EXISTS code_executions;
DROP TABLE IF EXISTS message_custom_fields;
DROP TABLE IF EXISTS custom_fields;
DROP TABLE IF EXISTS messages;
DROP TABLE IF EXISTS analyses;
DROP TABLE IF EXISTS conversations;
