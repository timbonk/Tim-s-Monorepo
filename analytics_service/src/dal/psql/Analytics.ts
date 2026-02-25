// ── Enums ──────────────────────────────────────────────────────────────────

export enum Medium {
  Unknown = 0,
  Voice = 1,
  Chat = 2,
  Email = 3,
  Translation = 4,
}

export enum Channel {
  Unknown = 0,
  // Voice channels (1-9)
  Phone = 1,
  WebVoice = 2,
  Sip = 3,
  // Chat channels (10-19)
  WebWidget = 11,
  Sms = 12,
  WhatsApp = 13,
  Slack = 14,
  Teams = 15,
  Telegram = 17,
  Api = 18,
  // Email channels (20-29)
  Email = 21,
}

export enum MessageRole {
  Unknown = 0,
  User = 1,
  Assistant = 2,
  System = 3,
  Tool = 4,
  HumanAgent = 5,
}

export enum HallucinationSeverity {
  None = 0,
  Low = 1,
  High = 2,
}

export enum HallucinationType {
  Unknown = 0,
  ToolMismatch = 1,
  FalseInformation = 2,
  ResolutionFabrication = 3,
  Other = 4,
}

export enum Environment {
  Production = 0,
  Development = 1,
  Staging = 2,
  Test = 3,
}

export enum ToolType {
  Unknown = 0,
  LlmAction = 1,
  CodeBlock = 2,
  System = 3,
}

export enum ToolStatus {
  Unknown = 0,
  Success = 1,
  Failure = 2,
  Timeout = 3,
}

export enum ConversationStatus {
  Unknown = 0,
  Active = 1,
  AwaitingCustomer = 2,
  UserEnded = 3,
  AgentEnded = 4,
  Transferred = 5,
  Failed = 6,
  Unreachable = 7,
  Voicemail = 8,
  Expired = 10,
}

export enum Sentiment {
  Unknown = 0,
  VeryHappy = 1,
  Happy = 2,
  Neutral = 3,
  Unhappy = 4,
}

export enum ResolutionStatus {
  Unknown = 0,
  Resolved = 1,
  Abandoned = 2,
  NotApplicable = 3,
  Transferred = 4,
}

// Which participant in a bilateral translation session
export enum TranslationSide {
  A = 1, // speaks side_a_language
  B = 2, // speaks side_b_language
}

export enum TranslationSessionStatus {
  Started = 0, // session created, waiting for both sides to join
  Active = 1, // both sides connected, session in progress
  Completed = 2, // session ended normally
  Failed = 3, // session ended due to error
  Expired = 4, // session timed out from inactivity
}

// ── Row interfaces (what PG returns) ───────────────────────────────────────

export interface DwrResultsIface {
  result: 'yes' | 'no' | 'unclear';
  csat_score: number;
  capture_method: 'voice' | 'sms';
  question_asked: boolean;
  feedback: string;
  sms: {
    phone_number: string;
    sent_at: Date;
    received_at: Date;
    sent_sid: string;
    received_sid: string;
  };
}

export interface ConversationIface {
  id: string;
  conversation_id: string;
  external_conversation_id: string | null;
  org_id: string;
  team_id: string;
  created_at: Date;
  updated_at: Date;
  finished_at: Date | null;
  medium: Medium;
  channel: Channel;
  status: ConversationStatus;
  ticket_type: string | null;
  agent_id: string;
  agent_template_id: string;
  agent_name: string;
  agent_version: number;
  experiment_id: string | null;
  environment: Environment;
  billing_sku: string | null;
  error_details: string | null;
  initialization_values: Record<string, unknown> | null;
  from_number: string | null;
  to_number: string | null;
  email_from: string | null;
  email_to: string[] | null;
  is_outbound: boolean | null;
  language_code: string | null;
  call_duration_ms: number | null;
  call_user_speaking_time_ms: number | null;
  call_agent_speaking_time_ms: number | null;
  call_recording_url: string | null;
  call_time_to_first_ai_turn_ms: number | null;
  call_time_to_answer_ms: number | null;
  transfer_to: string | null;
  parent_conversation_id: string | null;
  linked_conversation_ids: string[] | null;
  email_subject: string | null;
  email_group: string | null;
  email_labels: string[] | null;
}

export interface AnalysisIface {
  conversation_id: string;
  org_id: string;
  updated_at: Date;
  intent: string | null;
  disposition_reason: string | null;
  repeat_session: boolean | null;
  sentiment: Sentiment;
  sentiment_reasoning: string[];
  resolution_status: ResolutionStatus;
  resolution_reasoning: string[];
  summary: string | null;
  transfer_summary: string | null;
  tags: string[] | null;
  hallucination_severity: HallucinationSeverity | null;
  hallucination_type: HallucinationType | null;
  hallucination_result: boolean | null;
  hallucination_reasoning: string | null;
  csat: number | null;
  dwr: DwrResultsIface | null;
}

export interface MessageIface {
  conversation_id: string;
  org_id: string;
  message_index: number;
  sent_at: Date;
  role: MessageRole;
  content: string | null; // TODO: what format is this? should this be JSONB?
  tool_calls: Record<string, unknown>[] | null; // TODO: what format is this?
  tool_call_id: string | null;
  speech_id: string | null;
  duration_ms: number | null;
  eou_delay_ms: number | null;
  llm_ttft_ms: number | null;
  tts_ttfb_ms: number | null;
  e2e_latency_ms: number | null;
  input_tokens: number | null;
  output_tokens: number | null;
  sources: Record<string, unknown>[] | null;
  variable_store: Record<string, unknown> | null;
  email_message_id: string | null;
  cc: string[] | null;
  bcc: string[] | null;
}

export interface CustomFieldIface {
  conversation_id: string;
  org_id: string;
  field_name: string;
  string_val: string | null;
  number_val: number | null;
  boolean_val: boolean | null;
  json_val: Record<string, unknown> | null;
}

export interface MessageCustomFieldIface {
  conversation_id: string;
  org_id: string;
  message_index: number;
  field_name: string;
  string_val: string | null;
  number_val: number | null;
  boolean_val: boolean | null;
  json_val: Record<string, unknown> | null;
}

export interface CodeExecutionIface {
  conversation_id: string;
  org_id: string;
  call_index: number;
  message_index: number | null;
  executed_at: Date;
  tool_name: string;
  tool_type: ToolType;
  status: ToolStatus;
  duration_ms: number;
  input: Record<string, unknown> | null; // TODO: what format is this?
  output: Record<string, unknown> | null; // TODO: what format is this?
  error: string | null;
  logs: Record<string, unknown>[] | null;
}

export interface TranslationSessionIface {
  id: string; // internal UUID PK (uuidv7)
  session_id: string; // external ID from Redis (e.g. "ts_9f2d8a1c4e6b")
  org_id: string;
  team_id: string;
  created_at: Date;
  updated_at: Date;
  finished_at: Date | null;
  side_a_language: string; // BCP-47 tag (e.g. "es", "en-US", "es-PR")
  side_b_language: string; // BCP-47 tag
  side_a_endpointing_ms: number; // STT endpointing delay for side A
  side_b_endpointing_ms: number;
  side_a_silence_delay_ms: number; // silence before translating for side A
  side_b_silence_delay_ms: number;
  status: TranslationSessionStatus;
  side_a_linked_conversation_id: string | null; // voice conversation for side A
  side_b_linked_conversation_id: string | null; // voice conversation for side B
  error_details: string | null;
}

export interface TranslationTurnIface {
  translation_session_id: string; // FK to translation_sessions.id
  turn_index: number; // 0-indexed global sequence within session, ordered by started_at
  side: TranslationSide;
  started_at: Date;
  source_text: string | null; // STT output (what was spoken)
  translated_text: string | null; // LLM translation output
  stt_model: string; // e.g. "nova-3"
  translation_model: string; // e.g. "gpt-4.1-mini"
  tts_model: string; // e.g. "eleven_multilingual_v2"
  stt_duration_ms: number | null;
  translation_duration_ms: number | null;
  tts_duration_ms: number | null;
  e2e_latency_ms: number | null; // total pipeline latency
  error: string | null;
}

// ---------------------------------------------------------------------------
// Field metadata for query rewriting
// ---------------------------------------------------------------------------

export type ColumnType = 'string' | 'number' | 'boolean' | 'timestamp' | 'array';
type FieldMetadataTableName = 'conversations' | 'analyses';

interface FieldMetadataIface {
  table: FieldMetadataTableName;
  column: string;
  type: ColumnType;
  enum?: Record<string, number>;
}

// TypeScript numeric enums have bidirectional mapping at runtime: { Name: 0, 0: 'Name' }
// This helper extracts only the forward (name -> number) mappings
const enumValues = <T extends Record<string, string | number>>(e: T): Record<string, number> => {
  return Object.fromEntries(Object.entries(e).filter(([, v]) => typeof v === 'number')) as Record<
    string,
    number
  >;
};

export const FIELD_METADATA: Record<string, FieldMetadataIface> = {
  // conversations table (alias: c)
  conversation_id: { table: 'conversations', column: 'c.conversation_id', type: 'string' },
  external_conversation_id: {
    table: 'conversations',
    column: 'c.external_conversation_id',
    type: 'string',
  },
  org_id: { table: 'conversations', column: 'c.org_id', type: 'string' },
  team_id: { table: 'conversations', column: 'c.team_id', type: 'string' },
  created_at: { table: 'conversations', column: 'c.created_at', type: 'timestamp' },
  updated_at: { table: 'conversations', column: 'c.updated_at', type: 'timestamp' },
  finished_at: { table: 'conversations', column: 'c.finished_at', type: 'timestamp' },
  medium: { table: 'conversations', column: 'c.medium', type: 'number', enum: enumValues(Medium) },
  channel: {
    table: 'conversations',
    column: 'c.channel',
    type: 'number',
    enum: enumValues(Channel),
  },
  status: {
    table: 'conversations',
    column: 'c.status',
    type: 'number',
    enum: enumValues(ConversationStatus),
  },
  ticket_type: { table: 'conversations', column: 'c.ticket_type', type: 'string' },
  agent_id: { table: 'conversations', column: 'c.agent_id', type: 'string' },
  agent_template_id: { table: 'conversations', column: 'c.agent_template_id', type: 'string' },
  agent_name: { table: 'conversations', column: 'c.agent_name', type: 'string' },
  agent_version: { table: 'conversations', column: 'c.agent_version', type: 'number' },
  experiment_id: { table: 'conversations', column: 'c.experiment_id', type: 'string' },
  environment: {
    table: 'conversations',
    column: 'c.environment',
    type: 'number',
    enum: enumValues(Environment),
  },
  from_number: { table: 'conversations', column: 'c.from_number', type: 'string' },
  to_number: { table: 'conversations', column: 'c.to_number', type: 'string' },
  email_from: { table: 'conversations', column: 'c.email_from', type: 'string' },
  email_to: { table: 'conversations', column: 'c.email_to', type: 'array' },
  is_outbound: { table: 'conversations', column: 'c.is_outbound', type: 'boolean' },
  language_code: { table: 'conversations', column: 'c.language_code', type: 'string' },
  call_duration_ms: { table: 'conversations', column: 'c.call_duration_ms', type: 'number' },
  transfer_to: { table: 'conversations', column: 'c.transfer_to', type: 'string' },
  parent_conversation_id: {
    table: 'conversations',
    column: 'c.parent_conversation_id',
    type: 'string',
  },
  email_subject: { table: 'conversations', column: 'c.email_subject', type: 'string' },
  email_group: { table: 'conversations', column: 'c.email_group', type: 'string' },
  email_labels: { table: 'conversations', column: 'c.email_labels', type: 'array' },

  // analyses table (alias: a)
  intent: { table: 'analyses', column: 'a.intent', type: 'string' },
  disposition_reason: { table: 'analyses', column: 'a.disposition_reason', type: 'string' },
  repeat_session: { table: 'analyses', column: 'a.repeat_session', type: 'boolean' },
  sentiment: {
    table: 'analyses',
    column: 'a.sentiment',
    type: 'number',
    enum: enumValues(Sentiment),
  },
  resolution_status: {
    table: 'analyses',
    column: 'a.resolution_status',
    type: 'number',
    enum: enumValues(ResolutionStatus),
  },
  summary: { table: 'analyses', column: 'a.summary', type: 'string' },
  transfer_summary: { table: 'analyses', column: 'a.transfer_summary', type: 'string' },
  tags: { table: 'analyses', column: 'a.tags', type: 'array' },
  hallucination_severity: {
    table: 'analyses',
    column: 'a.hallucination_severity',
    type: 'number',
    enum: enumValues(HallucinationSeverity),
  },
  hallucination_type: {
    table: 'analyses',
    column: 'a.hallucination_type',
    type: 'number',
    enum: enumValues(HallucinationType),
  },
  hallucination_result: { table: 'analyses', column: 'a.hallucination_result', type: 'boolean' },
  csat: { table: 'analyses', column: 'a.csat', type: 'number' },
};
