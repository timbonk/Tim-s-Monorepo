import { TimezoneSelectOptions } from 'react-timezone-select';
import { ChatTicket, EmailTicket, VoiceTicket } from '../tickets/types';

export enum SortBy {
  CREATED_AT = 'created_at',
}

export enum SortOrder {
  DESC = 'desc',
  ASC = 'asc',
}

export enum TimePeriod {
  TODAY = 'today',
  YESTERDAY = 'yesterday',
  LAST_WEEK = 'last_week',
  LAST_MONTH = 'last_month',
}

export enum RunPeriod {
  DAILY = 'daily',
  WEEKLY = 'weekly',
  MONTHLY = 'monthly',
}

export enum InsightType {
  STATIC = 'static',
  DYNAMIC = 'dynamic',
}

export interface InsightsTicketTableFilter {
  ticket_medium: TicketMedium;
  sort_by: SortBy;
  sort_order: SortOrder;
  page: number;
  items_per_page: number;
  time_period: TimePeriod;
  tz_str: string;
  run_id?: string;
  insight_id?: string;
  team_id?: string;
}

export interface PaginationInfo {
  total: number;
  total_unfiltered: number;
  page: number;
  items_per_page: number;
  total_pages: number;
  has_next: boolean;
  has_previous: boolean;
}

export const TicketMedium = {
  VOICE: 'voice',
  CHAT: 'chat',
  EMAIL: 'email',
} as const;

export type TicketMedium = (typeof TicketMedium)[keyof typeof TicketMedium];

export interface InsightTicketStatistics {
  total_examined: number;
  percentage_with_signal: number;
  tickets_with_signal: number;
}

export interface InsightRunItem {
  org_id: string;
  action_items: string[];
  created_at: string;
  description: string;
  expected_improvement?: number;
  id: string;
  ticket_ids: string[];
  tickets: VoiceTicket[] | ChatTicket[];
  title: string;
  category?: InsightRunCategory;
}

export interface OrgInsightItem {
  created_at: string;
  id: string;
  org_id: string;
  // optional team scoping (foreign key ID)
  team?: string | null;
  name: string;
  description: string;
  ticket_medium: TicketMedium;
  sample_size: number;
  run_period: RunPeriod;
  org_id_to_submit?: string;
  summarization_prompt: string;
  // Newly added fields to match backend payload and enable safe edit flow
  ticket_filter_config: TicketFilterConfig;
  cluster_config: InsightClusterConfig;
  is_active: boolean;
  /**
   * Analyst objective – what the user wants to know from this Insight.
   * This mirrors the backend `objective` field but keeps the original
   * UI-friendly name used elsewhere in the codebase.
   */
  what_does_user_want_to_know?: string;
  // Returned by backend – canonical field name on Insight model
  objective?: string;
  // Optional agent template filter
  agent_template_id?: string | null;
  improvement_direction: InsightImprovementDirection;
  // Optional run-only override (not persisted): lookback start date (YYYY-MM-DD)
  start_date_override?: string;
}

export interface GetInsightRunsResponse {
  tickets: ChatTicket[] | VoiceTicket[] | EmailTicket[];
  pagination: PaginationInfo;
  runs: InsightRun[];
}

export enum InsightImprovementDirection {
  INCREASE = 'increase',
  DECREASE = 'decrease',
}

export interface InsightRun {
  created_at: string;
  id: string;
  insight: string;
  items: InsightRunItem[];
  org_id: string; // Added in response for convenience
  insight_name: string;
  ticket_medium: TicketMedium;
  ticket_statistics: InsightTicketStatistics;
  improvement_direction: InsightImprovementDirection;
}

export interface GetInsightsResponse {
  tickets: ChatTicket[] | VoiceTicket[] | EmailTicket[];
  pagination: PaginationInfo;
  runs: InsightRun[];
  selectedRun?: InsightRun;
}

export enum InsightRunClassification {
  TRANSFER_RATE_INSIGHT = 'TRANSFER_RATE_INSIGHT',
  CUSTOM = 'custom',
}

// -----------------------------------------------------------------------------
// Ticket-filter config shapes
// -----------------------------------------------------------------------------

export interface StaticFilterConfig {
  type: InsightType.STATIC;
  elastic_filter: Record<string, unknown>; // may be {}
}

export interface DynamicFilterConfig {
  type: InsightType.DYNAMIC;
  elastic_filter: Record<string, unknown>; // may be {}
  llm_based_filter: string; // natural-language prompt
}

export type TicketFilterConfig = StaticFilterConfig | DynamicFilterConfig;

export interface CreateInsightPayload {
  org_id: string;
  name: string;
  description: string;
  ticket_filter_config: TicketFilterConfig;
  cluster_config: InsightClusterConfig;
  ticket_medium: TicketMedium;
  sample_size: number;
  run_period: RunPeriod;
  is_active: boolean;
  what_does_user_want_to_know: string;
  agent_template_id?: string; // Optional agent template filter
  improvement_direction: InsightImprovementDirection;
  // FE may include for convenience; BE resolves and validates
  team_id?: string;
}

export interface InsightClusterConfig {
  enabled: boolean;
}

// -----------------------------------------------------------------------------
// Insight creation flow response types
// -----------------------------------------------------------------------------

export interface ClarifyResponse {
  extra_clarification_needed: true;
  question_to_ask_user: string | null;
}

// We only rely on the new Insight having an id (and potentially other fields).
// If you need more fields, extend this interface later.
export interface InsightCreationSuccess {
  id: string;
  [key: string]: unknown;
}

export type CreateInsightResponse = ClarifyResponse | InsightCreationSuccess;

export const isClarifyResponse = (r: CreateInsightResponse): r is ClarifyResponse => {
  return (r as ClarifyResponse).extra_clarification_needed === true;
};

export enum InsightRunCategory {
  POLICY_MODIFICATION = 'policy_modification',
  KNOWLEDGE_GAP = 'knowledge_gap',
  OTHER = 'other',
}
