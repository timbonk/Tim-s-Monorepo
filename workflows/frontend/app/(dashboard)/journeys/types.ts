import { TimezoneSelectOptions } from 'react-timezone-select';
import { ChatTicket, EmailTicket, VoiceTicket } from '../tickets/types';
import { DateRangeValue } from '@/components/ui/date-range-picker';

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

export const TicketMedium = {
  VOICE: 'voice',
  CHAT: 'chat',
  EMAIL: 'email',
} as const;

export type TicketMedium = (typeof TicketMedium)[keyof typeof TicketMedium];

export interface JourneyStep {
  value: string;
  label: string;
}

export interface JourneysTicketTableFilter {
  ticket_medium: TicketMedium;
  sort_by: SortBy;
  sort_order: SortOrder;
  page: number;
  items_per_page: number;
  tz_str: string;
  journey_id?: string;
  journey_steps?: string[];
  keywords?: string;
  // Add time_range like tickets table
  time_range?: {
    start_time: number;
    end_time: number;
    lookback: DateRangeValue;
    timezone: string;
  };
  // Add filter properties
  intents?: string[];
  sub_intents?: string[];
  call_mediums?: string[];
  tags?: string[];
  resolution_statuses?: string[];
  agents?: Array<{ agent_id: string; agent_name: string }>;
  groups?: string[];
  reasons?: string[];
  statuses?: string[];
  sentiments?: string[];
  ticket_types?: string[];
  to_numbers?: string[];
  api_names?: string[];
  api_statuses?: string[];
  repeat_sessions?: string[];
  sms_success?: string[];
  hallucination_severity?: string[];
  languages?: string[];
  duration_range?: { min: number; max: number };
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

export interface SankeyNode {
  id: number;
  name: string;
  level: number;
}

export interface SankeyLink {
  source: number;
  target: number;
  value: number;
}

export interface SankeyData {
  nodes: SankeyNode[];
  links: SankeyLink[];
}

export interface JourneyItem {
  id: string;
  org_id: string;
  name: string;
  description: string;
  created_at: Date;
  ticket_medium: TicketMedium;
  total_tickets: number;
  ticket_ids: string[];
  sankey_data: SankeyData;
}

export interface GetJourneysResponse {
  journeys: JourneyItem[];
  selectedJourney?: JourneyItem;
}

export interface GetJourneyTicketsResponse {
  tickets: ChatTicket[] | VoiceTicket[] | EmailTicket[];
  pagination: PaginationInfo;
}

export interface JourneyChartResponse {
  id: string;
  title: string;
  type: 'sankey';
  data: {
    chart_data: SankeyData;
  };
}

export interface JourneyInsightResponse {
  chart_data: SankeyData;
  ticket_ids: string[];
  pagination: PaginationInfo;
}
