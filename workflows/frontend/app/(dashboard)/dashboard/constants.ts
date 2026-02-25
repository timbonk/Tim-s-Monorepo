import { DateRangeValue } from '@/components/ui/date-range-picker';
import { SortBy, SortOrder, GlobalTicketFilter, TicketFilter, TicketMedium } from './types';
import dayjs from 'dayjs';
import { DEFAULT_TIMEZONE } from '@/utils/constants';

/**
 * Default filter configuration for global filters across screens
 */
export const DEFAULT_GLOBAL_TICKET_FILTER: GlobalTicketFilter = {
  ticket_medium: TicketMedium.VOICE,
  time_range: {
    start_time: dayjs().subtract(1, 'week').valueOf(),
    end_time: dayjs().valueOf(),
    lookback: 'last1week' as DateRangeValue,
    timezone: DEFAULT_TIMEZONE,
  },
  experiment_ids: [],
  agent_versions: [],
  selected_agent_template_id: '',
};

/**
 * Default filter configuration specific to the tickets table
 */
export const DEFAULT_TICKETS_TABLE_FILTER: TicketFilter = {
  ticket_medium: TicketMedium.VOICE,
  time_range: {
    start_time: Date.now() - 24 * 60 * 60 * 1000,
    end_time: Date.now(),
    lookback: DateRangeValue.LAST_1_DAY,
    timezone: DEFAULT_TIMEZONE,
  },
  sort_by: SortBy.CREATED_AT,
  sort_order: SortOrder.DESC,
  page: 1,
  items_per_page: 50,
  additional_conversation_ids: [],
  conversation_ids: [],
  agent_ids: [],
  keywords: [],
  notes: [],
  status: [],
  resolution_statuses: [],
  reasons: [],
  sentiments: [],
  api_names: [],
  intents: [],
  api_statuses: [],
  repeat_sessions: [],
  tags: [],
  agents: [],
  versions: [],
  groups: [],
  to_numbers: [],
  ticket_types: [],
  hallucination_severity: [],
  languages: [],
  sms_success: [],
  environments: [],
  has_human_transcript: undefined,
  duration_range: {
    min: 0,
    max: 0,
  },
};

export const DATE_RANGE_VALUE_TO_FILTER: Record<
  Exclude<DateRangeValue, 'none'>,
  GlobalTicketFilter['time_range']['start_time']
> = {
  last1hour: dayjs().subtract(1, 'hour').valueOf(),
  last6hours: dayjs().subtract(6, 'hours').valueOf(),
  last1day: dayjs().subtract(1, 'day').valueOf(),
  last1week: dayjs().subtract(1, 'week').valueOf(),
  last1month: dayjs().subtract(1, 'month').valueOf(),
  custom: dayjs().subtract(1, 'week').valueOf(),
};

// Dashboard view names
export const INTENTS_DRILLDOWN_VIEW_NAME = 'Intents Drill Down';

// Agent filter constants
export const AGENT_NONE_VALUE = '__none__';

// Sentinel label constants/helpers for Intents Drilldown collapsed legend
export const FILTERED_LABEL_PREFIX = 'Filtered:';
export const FILTERED_LABEL_SINGLE = 'Filtered';
export const FILTERED_LABEL_JOINER = ' → ';

export const isFilteredLabel = (label: unknown): label is string =>
  typeof label === 'string' && label.startsWith(FILTERED_LABEL_PREFIX);

export const stripFilteredFromArray = (arr: unknown[]): string[] =>
  (Array.isArray(arr) ? arr : []).filter(
    (s): s is string => typeof s === 'string' && !isFilteredLabel(s),
  );

export const makeFilteredLabel = (parts: string[]): string =>
  parts.length
    ? `${FILTERED_LABEL_PREFIX} ${parts.join(FILTERED_LABEL_JOINER)}`
    : FILTERED_LABEL_SINGLE;
