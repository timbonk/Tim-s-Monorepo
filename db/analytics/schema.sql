\restrict dbmate

-- Dumped from database version 18.1 (Homebrew)
-- Dumped by pg_dump version 18.1 (Homebrew)

SET statement_timeout = 0;
SET lock_timeout = 0;
SET idle_in_transaction_session_timeout = 0;
SET transaction_timeout = 0;
SET client_encoding = 'UTF8';
SET standard_conforming_strings = on;
SELECT pg_catalog.set_config('search_path', '', false);
SET check_function_bodies = false;
SET xmloption = content;
SET client_min_messages = warning;
SET row_security = off;

SET default_tablespace = '';

SET default_table_access_method = heap;

--
-- Name: analyses; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.analyses (
    conversation_id uuid NOT NULL,
    org_id uuid NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL,
    intent text,
    disposition_reason text,
    repeat_session boolean,
    sentiment smallint NOT NULL,
    sentiment_reasoning text[] NOT NULL,
    resolution_status smallint NOT NULL,
    resolution_reasoning text[] NOT NULL,
    summary text,
    transfer_summary text,
    tags text[],
    hallucination_severity smallint,
    hallucination_type smallint,
    hallucination_result boolean,
    hallucination_reasoning text,
    csat integer,
    dwr jsonb
);


--
-- Name: code_executions; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.code_executions (
    conversation_id uuid NOT NULL,
    org_id uuid NOT NULL,
    call_index integer NOT NULL,
    message_index integer,
    executed_at timestamp with time zone NOT NULL,
    tool_name text NOT NULL,
    tool_type smallint NOT NULL,
    status smallint NOT NULL,
    duration_ms integer NOT NULL,
    input jsonb,
    output jsonb,
    error text,
    logs jsonb
);


--
-- Name: conversations; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.conversations (
    id uuid DEFAULT uuidv7() NOT NULL,
    conversation_id text NOT NULL,
    external_conversation_id text,
    org_id uuid NOT NULL,
    team_id uuid NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL,
    finished_at timestamp with time zone,
    medium smallint NOT NULL,
    channel smallint NOT NULL,
    status smallint NOT NULL,
    ticket_type text,
    agent_id uuid NOT NULL,
    agent_template_id uuid NOT NULL,
    agent_name text NOT NULL,
    agent_version integer,
    experiment_id text,
    environment smallint DEFAULT 0 NOT NULL,
    billing_sku text,
    error_details text,
    initialization_values jsonb,
    from_number text,
    to_number text,
    email_from text,
    email_to text[],
    is_outbound boolean,
    language_code text,
    call_duration_ms integer,
    call_user_speaking_time_ms integer,
    call_agent_speaking_time_ms integer,
    call_recording_url text,
    call_time_to_first_ai_turn_ms integer,
    call_time_to_answer_ms integer,
    transfer_to text,
    parent_conversation_id text,
    linked_conversation_ids text[],
    email_subject text,
    email_group text,
    email_labels text[]
);


--
-- Name: custom_fields; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.custom_fields (
    conversation_id uuid NOT NULL,
    org_id uuid NOT NULL,
    field_name text NOT NULL,
    string_val text,
    number_val real,
    boolean_val boolean,
    json_val jsonb
);


--
-- Name: message_custom_fields; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.message_custom_fields (
    conversation_id uuid NOT NULL,
    org_id uuid NOT NULL,
    message_index integer NOT NULL,
    field_name text NOT NULL,
    string_val text,
    number_val real,
    boolean_val boolean,
    json_val jsonb
);


--
-- Name: messages; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.messages (
    conversation_id uuid NOT NULL,
    org_id uuid NOT NULL,
    message_index integer NOT NULL,
    sent_at timestamp with time zone NOT NULL,
    role smallint NOT NULL,
    content text,
    tool_calls jsonb,
    tool_call_id text,
    speech_id text,
    duration_ms integer,
    eou_delay_ms integer,
    llm_ttft_ms integer,
    tts_ttfb_ms integer,
    e2e_latency_ms integer,
    input_tokens integer,
    output_tokens integer,
    sources jsonb,
    variable_store jsonb,
    email_message_id text,
    cc text[],
    bcc text[]
);


--
-- Name: schema_migrations; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.schema_migrations (
    version character varying NOT NULL
);


--
-- Name: analyses analyses_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.analyses
    ADD CONSTRAINT analyses_pkey PRIMARY KEY (conversation_id);


--
-- Name: code_executions code_executions_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.code_executions
    ADD CONSTRAINT code_executions_pkey PRIMARY KEY (conversation_id, call_index);


--
-- Name: conversations conversations_conversation_id_org_id_key; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.conversations
    ADD CONSTRAINT conversations_conversation_id_org_id_key UNIQUE (conversation_id, org_id);


--
-- Name: conversations conversations_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.conversations
    ADD CONSTRAINT conversations_pkey PRIMARY KEY (id);


--
-- Name: custom_fields custom_fields_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.custom_fields
    ADD CONSTRAINT custom_fields_pkey PRIMARY KEY (conversation_id, field_name);


--
-- Name: message_custom_fields message_custom_fields_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.message_custom_fields
    ADD CONSTRAINT message_custom_fields_pkey PRIMARY KEY (conversation_id, message_index, field_name);


--
-- Name: messages messages_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.messages
    ADD CONSTRAINT messages_pkey PRIMARY KEY (conversation_id, message_index);


--
-- Name: schema_migrations schema_migrations_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.schema_migrations
    ADD CONSTRAINT schema_migrations_pkey PRIMARY KEY (version);


--
-- Name: analyses analyses_conversation_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.analyses
    ADD CONSTRAINT analyses_conversation_id_fkey FOREIGN KEY (conversation_id) REFERENCES public.conversations(id) ON DELETE CASCADE;


--
-- Name: code_executions code_executions_conversation_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.code_executions
    ADD CONSTRAINT code_executions_conversation_id_fkey FOREIGN KEY (conversation_id) REFERENCES public.conversations(id) ON DELETE CASCADE;


--
-- Name: custom_fields custom_fields_conversation_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.custom_fields
    ADD CONSTRAINT custom_fields_conversation_id_fkey FOREIGN KEY (conversation_id) REFERENCES public.conversations(id) ON DELETE CASCADE;


--
-- Name: message_custom_fields message_custom_fields_conversation_id_message_index_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.message_custom_fields
    ADD CONSTRAINT message_custom_fields_conversation_id_message_index_fkey FOREIGN KEY (conversation_id, message_index) REFERENCES public.messages(conversation_id, message_index) ON DELETE CASCADE;


--
-- Name: messages messages_conversation_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.messages
    ADD CONSTRAINT messages_conversation_id_fkey FOREIGN KEY (conversation_id) REFERENCES public.conversations(id) ON DELETE CASCADE;


--
-- PostgreSQL database dump complete
--

\unrestrict dbmate


--
-- Dbmate schema migrations
--

INSERT INTO public.schema_migrations (version) VALUES
    ('20260128193613'),
    ('20260130232543'),
    ('20260223082527');
