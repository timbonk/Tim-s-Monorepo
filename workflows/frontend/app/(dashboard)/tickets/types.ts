import { ContentItem, ExternalMessageRole, MessageRole, OpenAIMessage } from '../agents/types';
import { CustomFieldType } from '@/app/(dashboard)/custom_fields/types';
import { DateRangeValue } from '@/components/ui/date-range-picker';

export enum ResolutionStatus {
  RESOLVED = 'resolved',
  UNRESOLVED = 'unresolved',
  ABANDONED = 'abandoned',
  NOT_APPLICABLE = 'not_applicable',
  TRANSFERRED = 'transferred',
}

export enum CustomFieldFilterMode {
  PRESENCE = '__presence__',
}

// Number range format: {gte?: number, lte?: number}
export interface NumberRange {
  gte?: number;
  lte?: number;
}

export enum TicketStatus {
  PENDING = 'pending', // Tickets (prod): Chat (Zepto), email
  PROCESSING = 'processing', // Tickets (prod): Chat (Zepto), email
  STARTED = 'started', // Tickets (prod): Voice
  CLOSED = 'closed', // Tickets (prod): Chat (Zepto), email
  TRANSFERRED = 'transferred', // Tickets (prod): voice, chat (Zepto)
  USER_ENDED = 'user_ended', // Tickets (prod): voice
  AGENT_ENDED = 'agent_ended', // Tickets (prod): voice
  EXPIRED = 'expired', // Tickets (prod): voice

  // Ticket statuses not in prod mapping but used in StatusCell
  ERROR = 'error', // Legacy, not seeing in any prod tickets
  FAILED = 'failed', // Legacy, not seeing in any prod tickets
  LIVE = 'LIVE',
  DRAFT = 'DRAFT',
  APPROVED = 'approved',
  REJECTED = 'rejected',
}

export enum CountOfField {
  TOTAL_TICKETS = 'total_tickets',
  LIVE_TICKETS = 'live_tickets',
  TRANSFERRED_TICKETS = 'transferred_tickets',
  RESOLVED_TICKETS = 'resolved_tickets',
  FAILED_TICKETS = 'failed_tickets',
}

export interface TimeRange {
  start_time: number;
  end_time: number;
  lookback: DateRangeValue;
  timezone: string;
}

export interface AgentNameOption {
  agent_id: string;
  agent_name: string;
}

export enum DWRResult {
  YES = 'YES',
  NO = 'NO',
  UNCLEAR = 'UNCLEAR',
}

export enum DWRCaptureMethod {
  VOICE = 'voice',
  SMS = 'sms',
}

export interface DWRData {
  result?: DWRResult; // Optional - not present when CSAT mode is used
  csat_score?: number; // CSAT score when in CSAT mode
  feedback?: string;
  capture_method: DWRCaptureMethod;
}

export interface CommonTicketFields {
  agent_config?: Record<string, any>;
  agent_name?: string;
  agent_id?: string;
  agent_version?: number | null;
  created_at: number;
  duration_seconds?: number | null;
  finished_at?: number | null;
  reason?: string | null;
  status: TicketStatus;
}

// Custom field as extracted from ticket session analysis
export interface TicketCustomField {
  name: string;
  field_type: CustomFieldType;
  string_val?: string | null;
  number_val?: number | null;
  boolean_val?: boolean | null;
  json_val?: Record<string, any> | Array<any> | null;
}

export interface SessionAnalysis {
  sentiment_reasoning: string[];
  summary: string;
  sentiment: string;
  tags: string[];
  resolution_reasoning: string[];
  resolution_status: ResolutionStatus;
  transfer_summary: string;
  // Extracted custom fields present in ES for this ticket
  custom_fields?: TicketCustomField[];
}

export enum HallucinationSeverity {
  HIGH = 'High',
  LOW = 'Low',
  NONE = 'None',
}

export interface HallucinationBeta {
  reasoning?: string;
  result: boolean;
  severity: HallucinationSeverity;
  type?: 'tool_mismatch' | 'false_information' | 'resolution_fabrication' | 'other';
}

export interface ChatTicket extends CommonTicketFields {
  conversation_id: string;
  messages: OpenAIMessage[];
  session_analysis: SessionAnalysis;
  hallucination_beta?: HallucinationBeta;
  notes?: string[];
  ticket_type: string;
  chat_tags: string[];
  experiment_id?: string;
  experiment_name?: string;
  traffic_percentage?: number;
  intent?: string;
  sentiment?: string;
  environment?: string;
}

export enum Sentiment {
  VERY_HAPPY = 'very_happy',
  HAPPY = 'happy',
  NEUTRAL = 'neutral',
  UNHAPPY = 'unhappy',
}
export interface LLMMetrics {
  avg_ttft?: number;
  p95_ttft?: number;
}

export interface TTSMetrics {
  avg_ttfb?: number;
  p95_ttfb?: number;
}

export interface E2EMetrics {
  avg_e2e?: number;
  p95_e2e?: number;
}

export interface CallQualityMetrics {
  llm?: LLMMetrics;
  tts?: TTSMetrics;
  e2e?: E2EMetrics;
}

export interface VoiceTicket extends CommonTicketFields {
  call_id: string;
  call_medium: string;
  call_quality_metrics?: CallQualityMetrics;
  call_tags: string[];
  error_details: string;
  from_number: string;
  geo_location: Record<string, number>;
  sentiment_score: number;
  to_number: string;
  incorrect_interrupts: number;
  transcript: Record<string, any>[];
  messages: OpenAIMessage[];
  transfer_to: string;
  recording_url: string;
  repeat_session?: boolean;
  session_analysis: SessionAnalysis;
  hallucination_beta?: HallucinationBeta;
  experiment_id?: string;
  experiment_name?: string;
  traffic_percentage?: number;
  intent?: string;
  sub_intents?: string[];
  subintent_levels?: SubintentLevels;
  agent_id: string;
  agent_name: string;
  sentiment?: string;
  initialization_values?: Record<string, any>;
  environment?: string;
  is_outbound?: boolean;
  linked_call_ids?: string[];
  parent_call_id?: string;
  dwr?: DWRData;
  human_transcript?: string;
}

export type SubintentLevels = {
  l1?: string;
  l2?: string;
  l3?: string;
  l4?: string;
  l5?: string;
};

export const isVoiceTicket = (ticket: any): ticket is VoiceTicket => {
  return (
    ticket &&
    typeof ticket === 'object' &&
    'recording_url' in ticket &&
    Boolean(ticket.recording_url)
  );
};

export interface EmailItem {
  email?: string;
  name?: string;
  metadata?: Record<string, any>;
}

export interface EmailAttachment {
  content_type?: string;
  filename?: string;
  size?: number;
  url?: string;
}

export interface EmailMessage {
  role: MessageRole | ExternalMessageRole;
  content: null | string | ContentItem[];
  tool_call_id?: string;
  tool_calls?: any;
  final?: boolean;
  attachments?: EmailAttachment;
  bcc?: EmailAttachment;
  cc?: EmailAttachment;
}

export interface EmailTicket extends CommonTicketFields {
  conversation_id: string;
  messages: EmailMessage[];
  ticket_type?: string;
  csat?: number;
  description?: string;
  email_from?: EmailItem;
  email_to?: EmailItem;
  notes?: string;
  subject?: string;
  tags?: string[];
  session_analysis?: SessionAnalysis;
}

export type Ticket = VoiceTicket | ChatTicket | EmailTicket;

export interface PaginationInfo {
  total: number;
  total_unfiltered: number;
  page: number;
  items_per_page: number;
  total_pages: number;
  has_next: boolean;
  has_previous: boolean;
}

export interface AggregationItem {
  name: string;
  value: number;
}

export interface MultiBarResponse {
  series: {
    name: string;
    values: number[];
  };
  xAxis: string;
}

export interface GetTicketsResponse {
  additional_tickets?: ChatTicket[];
  tickets: VoiceTicket[] | ChatTicket[];
  pagination: PaginationInfo;
  error?: string;
  filters?: {
    unique_ticket_type: string[];
    unique_status: string[];
    unique_reason: string[];
    duration_ranges: { key: string; value: string }[];
  };
}

export interface AddTestCaseParams {
  agent_id?: string;
  agent_template_id?: string;
  ticket_medium: TicketMedium;
  call_id: string;
  name?: string;
  description?: string;
}

export const TicketMedium = {
  VOICE: 'voice',
  CHAT: 'chat',
  EMAIL: 'email',
} as const;

export type TicketMedium = (typeof TicketMedium)[keyof typeof TicketMedium];

export interface ExperimentOption {
  experiment_id: string;
  experiment_name: string;
}

export interface Filters {
  unique_agents: AgentNameOption[];
  unique_ticket_type: string[];
  unique_status: string[];
  unique_experiments: ExperimentOption[];
  unique_versions: number[];
  unique_reason: string[];
  unique_groups: string[];
  unique_sentiments: string[];
  unique_tags: string[];
  unique_to_numbers: string[];
  unique_resolution_statuses: string[];
  unique_repeat_sessions: string[];
  unique_api_names: string[];
  unique_intents: string[];
  unique_sub_intents: string[];
  unique_api_statuses: string[];
  unique_hallucination_severity: HallucinationSeverity[];
  unique_languages: string[];
  unique_sms_success: string[];
  unique_environments: string[];
  unique_dwr_results: string[];
  unique_dwr_capture_methods: string[];
  duration_ranges: { key: string; value: number }[];
  custom_fields?: CustomFieldFilterOption[];
}

export interface CustomFieldFilterOption {
  id: string;
  name: string;
  field_type: CustomFieldType;
  options?: string[];
}

export interface ChatMessage {
  role: string;
  content: string | any;
  time: string;
}

export class KWMatch {
  keyword: string;
  message: string;

  constructor(keyword: string, message: string) {
    this.keyword = keyword;
    this.message = message;
  }
}

export enum ActiveTab {
  OVERVIEW = 'overview',
  TICKETS = 'tickets',
  ANALYTICS = 'analytics',
}

export interface HistoryTicket {
  call_id: string;
  created_at: number;
  duration_seconds?: number;
  reason?: string;
  ticket_type?: string;
  summary?: string;
  status: TicketStatus;
  agent_name?: string;
  resolution_status?: string;
}

export interface GetVoiceTicketHistoryResponse {
  count: number;
  tickets: HistoryTicket[];
}

export enum Environment {
  PROD = 'prod',
  DEV = 'dev',
  HUMAN_AGENT = 'human_agent',
}

export interface TicketsTableViewFilter {
  field: string;
  values: string[];
}

export interface TicketsTableView {
  id: string;
  name: string;
  ticket_medium: TicketMedium;
  columns: string[];
  primary_columns: string[];
  filters: TicketsTableViewFilter[];
}

export interface ExplainReasoningParams {
  ticket_id: string;
  message_index: number;
  ticket_medium: string;
}

export interface ExplainReasoningResponse {
  user_summary: string;
  general_explanation: string;
  policy_references: {
    policy_name: string;
    explanation: string;
    relevant_policy_excerpt: string;
  }[];
  message_content: string;
}

export interface TicketSet {
  id: string;
  name: string;
  description: string;
  ticket_medium: TicketMedium;
  ticket_count: number;
  created_by: string;
  created_at: string;
  updated_at: string;
  team_id?: string;
}
