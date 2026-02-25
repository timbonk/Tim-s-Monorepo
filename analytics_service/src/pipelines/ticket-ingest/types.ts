/** Wire format for creating a conversation. Required fields match PG NOT NULL columns. */
export interface ConversationCreateIface {
  team_id: string;
  medium: number;
  channel: number;
  status: number;
  agent_id: string;
  agent_template_id: string;
  agent_name: string;
  agent_version: number;
  environment?: number;
  created_at?: string;
  finished_at?: string;
  external_conversation_id?: string;
  ticket_type?: string;
  experiment_id?: string;
  billing_sku?: string;
  error_details?: string;
  initialization_values?: Record<string, unknown>;
  from_number?: string;
  to_number?: string;
  email_from?: string;
  email_to?: string[];
  is_outbound?: boolean;
  language_code?: string;
  call_duration_ms?: number;
  call_user_speaking_time_ms?: number;
  call_agent_speaking_time_ms?: number;
  call_recording_url?: string;
  call_time_to_first_ai_turn_ms?: number;
  call_time_to_answer_ms?: number;
  transfer_to?: string;
  parent_conversation_id?: string;
  linked_conversation_ids?: string[];
  email_subject?: string;
  email_group?: string;
  email_labels?: string[];
}

/** Wire format for updating a conversation. All fields optional. */
export type ConversationUpdateIface = Partial<ConversationCreateIface>;

/** Wire format for upserting an analysis. */
export interface AnalysisWriteIface {
  intent?: string | null;
  disposition_reason?: string | null;
  repeat_session?: boolean | null;
  sentiment: number;
  sentiment_reasoning: string[];
  resolution_status: number;
  resolution_reasoning: string[];
  summary?: string | null;
  transfer_summary?: string | null;
  tags?: string[] | null;
  hallucination_severity?: number | null;
  hallucination_type?: number | null;
  hallucination_result?: boolean | null;
  hallucination_reasoning?: string | null;
  csat?: number | null;
  dwr?: Record<string, unknown> | null;
}

/** Wire format for upserting a message. Timestamps are ISO strings. */
export interface MessageWriteIface {
  message_index: number;
  role: number;
  sent_at: string;
  content?: string | null;
  tool_calls?: unknown | null;
  tool_call_id?: string | null;
  speech_id?: string | null;
  duration_ms?: number | null;
  eou_delay_ms?: number | null;
  llm_ttft_ms?: number | null;
  tts_ttfb_ms?: number | null;
  e2e_latency_ms?: number | null;
  input_tokens?: number | null;
  output_tokens?: number | null;
  sources?: unknown | null;
  variable_store?: unknown | null;
  email_message_id?: string | null;
  cc?: string[] | null;
  bcc?: string[] | null;
}

/** Wire format for inserting a code execution. Timestamps are ISO strings. */
export interface CodeExecutionWriteIface {
  call_index: number;
  executed_at: string;
  tool_name: string;
  tool_type: number;
  status: number;
  duration_ms: number;
  message_index?: number | null;
  input?: Record<string, unknown> | null;
  output?: Record<string, unknown> | null;
  error?: string | null;
  logs?: unknown | null;
}

/** Wire format for inserting a custom field (what Python sends). */
export interface CustomFieldWriteIface {
  field_name: string;
  string_val?: string | null;
  number_val?: number | null;
  boolean_val?: boolean | null;
  json_val?: Record<string, unknown> | null;
}

/** Wire format for inserting a message-level custom field (what Python sends). */
export interface MessageCustomFieldWriteIface {
  message_index: number;
  field_name: string;
  string_val?: string | null;
  number_val?: number | null;
  boolean_val?: boolean | null;
  json_val?: Record<string, unknown> | null;
}
