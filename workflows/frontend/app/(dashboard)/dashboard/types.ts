import { ContentItem, ExternalMessageRole, MessageRole, OpenAIMessage } from '../agents/types';
import { DateRangeValue } from '@/components/ui/date-range-picker';
import { AgentNameOption, NumberRange } from '../tickets/types';
import { ChartFilter } from '@/app/utils/charts/types';

export enum SortBy {
  CREATED_AT = 'created_at',
  SENTIMENT = 'session_analysis.sentiment',
  FROM_NUMBER = 'from_number',
  RESOLUTION_STATUS = 'session_analysis.resolution_status',
  DURATION_SECONDS = 'duration_seconds',
  TICKET_TYPE = 'ticket_type',
  SUBJECT = 'subject',
  STATUS = 'status',
}

export enum SortOrder {
  DESC = 'desc',
  ASC = 'asc',
}

export enum CountOfField {
  TOTAL_TICKETS = 'total_tickets',
  LIVE_TICKETS = 'live_tickets',
  TRANSFERRED_TICKETS = 'transferred_tickets',
  RESOLVED_TICKETS = 'resolved_tickets',
  FAILED_TICKETS = 'failed_tickets',
}

export enum ChartToggleView {
  COUNT = 'count',
  PERCENTAGE = 'percentage',
}

export enum StatSummaryIcon {
  LIVE = 'live',
  RESOLVED = 'resolved',
  TOTAL = 'total',
  TRANSFERRED = 'transferred',
  POSITIVE_SENTIMENT = 'positiveSentiment',
}

export interface TimeRange {
  timezone: string;
  start_time: number;
  end_time: number;
  lookback?: DateRangeValue;
  xtd_period?: 'mtd' | 'qtd' | 'ytd';
}

export interface GlobalTicketFilter {
  dashboard_view_id?: string;
  ticket_medium: TicketMedium;
  time_range: TimeRange;
  experiment_ids?: string[];
  agent_versions?: (number | null)[];
  selected_agent_template_id?: string;
  // Drill-down filters for Intents Drill Down view
  intents?: string[];
  sub_intents?: string[];
  // For forward-compatibility; FE still uses sub_intents array
  subintent_levels?: SubintentLevels;
}

export type SubintentLevels = {
  l1?: string;
  l2?: string;
  l3?: string;
  l4?: string;
  l5?: string;
};

export interface TicketFilter extends GlobalTicketFilter {
  team_id?: string;
  customer_org_id?: string;
  additional_conversation_ids?: string[];
  conversation_ids?: string[];
  agent_ids?: string[];
  experiment_ids?: string[];
  versions?: (number | null)[];
  keywords?: string[];
  notes?: string[];
  status?: string[];
  reasons?: string[];
  api_names?: string[];
  api_statuses?: string[];
  repeat_sessions?: string[];
  sms_success?: string[];
  tags?: string[];
  intents?: string[];
  sub_intents?: string[];
  to_numbers?: string[];
  resolution_statuses?: string[];
  agents?: AgentNameOption[];
  groups?: string[];
  sentiments?: string[];
  hallucination_severity: string[];
  is_outbound?: boolean[];
  duration_range: {
    min: number;
    max: number;
  };
  languages?: string[];
  ticket_types?: string[];
  environments?: string[];
  dwr_results?: string[];
  dwr_capture_methods?: string[];
  high_latency?: boolean;
  use_sentiment_or_reasons?: boolean; // Enable OR logic between sentiments and reasons filters
  has_human_transcript?: boolean;
  sales_mode?: boolean;
  sort_by: SortBy;
  sort_order: SortOrder;
  page: number;
  items_per_page: number;
  custom_fields?: Record<string, (boolean | number | string | NumberRange)[]>; // Custom fields: key = custom_field_id, value = typed selected values (bool for BOOLEAN, number for NUMBER, string for STRING/SELECTOR, NumberRange for NUMBER range filters)
  // When false (default), only return fields needed for table view (performance optimization)
  // When true, return all fields including messages, full agent_config, etc. for ticket sheet
  include_full_details?: boolean;
}

export enum Sentiment {
  VERY_HAPPY = 'very_happy',
  HAPPY = 'happy',
  NEUTRAL = 'neutral',
  UNHAPPY = 'unhappy',
}

export interface SessionAnalysis {
  sentiment_reasoning: string[];
  summary: string;
  sentiment: Sentiment;
  tags: string[];
}

export interface CommonTicketFields {
  agent_config?: Record<string, any>;
  agent_id?: string;
  agent_version?: number | null;
  created_at: number;
  duration_seconds?: number | null;
  finished_at?: number | null;
  reason?: string | null;
  status: string;
}

export interface ChatTicket extends CommonTicketFields {
  conversation_id: string;
  messages: OpenAIMessage[];
  notes?: string[];
  ticket_type: string;
  session_analysis?: SessionAnalysis;
}

export interface VoiceTicket extends CommonTicketFields {
  call_id: string;
  call_medium: string;
  call_quality_metrics?: Record<string, number>;
  call_tags: string[];
  error_details: string;
  from_number: string;
  geo_location: Record<string, number>;
  sentiment_score: number;
  to_number: string;
  transcript: Record<string, any>[];
  messages: OpenAIMessage[];
  transfer_to: string;
  recording_url: string;
  session_analysis?: SessionAnalysis;
}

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
}

export interface PaginationInfo {
  total: number;
  page: number;
  items_per_page: number;
  total_pages: number;
  has_next: boolean;
  has_previous: boolean;
}

export interface GetTicketsResponse {
  tickets: ChatTicket[];
  pagination: PaginationInfo;
  error?: string;
  filters?: {
    unique_ticket_type: string[];
    unique_status: string[];
    unique_reason: string[];
    duration_ranges: { key: string; value: string }[];
  };
}

export const TicketMedium = {
  VOICE: 'voice',
  CHAT: 'chat',
  EMAIL: 'email',
} as const;

// Filter field constants (must match backend FilterField enum values)
export const FILTER_FIELD = {
  AGENT_TEMPLATE: 'agent_template',
} as const;

// View-level chart filters (received from backend) - same structure as ChartFilter but without id and chart
export type ViewChartFilter = Omit<ChartFilter, 'id' | 'chart'>;

export interface DashboardView {
  id: string;
  name: string;
  ticket_medium: TicketMedium;
  team_id?: string;
  chart_filters?: ViewChartFilter[];
}

export type TicketMedium = (typeof TicketMedium)[keyof typeof TicketMedium];

// signals removed

export interface Filters {
  unique_agents: string[];
  unique_ticket_type: string[];
  unique_status: string[];
  unique_reason: string[];
  unique_hallucination_severity: string[];
  duration_ranges: { key: string; value: number }[];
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

export interface TicketTypeStats {
  name: string;
  count: number;
  percentage: number;
  transfer_rate: number;
}

export interface StatusBreakdown {
  status: string;
  total_count: number;
  total_percentage: number;
  ticket_types: TicketTypeStats[];
}

interface Metric {
  name: string;
  total_count?: number;
  total_percentage?: number;
  transfer_rate?: number;
  percentage_change?: number;
  trend?: 'up' | 'down';
  breakdown?: Array<{
    name?: string;
    count?: number;
    percentage?: number;
    transfer_rate?: number;
  }>;
}

export interface ResolutionRateResponse {
  total_count: number;
  total_transfer_rate: number;
  metrics: Metric[];
}
