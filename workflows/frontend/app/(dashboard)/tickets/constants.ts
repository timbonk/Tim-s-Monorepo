import { DateRangeValue } from '@/components/ui/date-range-picker';
import { PaginationInfo, TicketMedium } from './types';
import { SortBy, SortOrder, TicketFilter } from '@/app/(dashboard)/dashboard/types';
import dayjs from 'dayjs';
import { DEFAULT_TIMEZONE } from '@/utils/constants';

export const ONE_HOUR_IN_SEC = 1 * 60 * 60;
export const ONE_DAY_IN_SEC = ONE_HOUR_IN_SEC * 24;
export const ONE_WEEK_IN_SEC = ONE_DAY_IN_SEC * 7;
export const ONE_MONTH_IN_SEC = ONE_DAY_IN_SEC * 30;
export const ONE_YEAR_IN_SEC = ONE_DAY_IN_SEC * 365;

/**
 * Default filter configuration for analytics queries
 */
export const DEFAULT_TICKET_FILTER: TicketFilter = {
  ticket_medium: TicketMedium.CHAT,
  sort_by: SortBy.CREATED_AT,
  sort_order: SortOrder.DESC,
  page: 1,
  items_per_page: 50,
  time_range: {
    start_time: dayjs().subtract(1, 'month').valueOf(),
    end_time: dayjs().valueOf(),
    lookback: DateRangeValue.LAST_1_MONTH, // Used internally for date picker state
    timezone: DEFAULT_TIMEZONE,
  },
  conversation_ids: [],
  agent_ids: [],
  experiment_ids: [],
  keywords: [],
  notes: [],
  status: [],
  reasons: [],
  tags: [],
  sub_intents: [],
  agents: [],
  ticket_types: [],
  hallucination_severity: [],
  languages: [],
  sms_success: [],
  dwr_results: [],
  dwr_capture_methods: [],
  has_human_transcript: undefined,
  duration_range: {
    min: 0,
    max: 0,
  },
  custom_fields: {},
};

export const DEFAULT_PAGINATION: PaginationInfo = {
  total: 0,
  total_unfiltered: 0,
  page: 1,
  items_per_page: 20,
  total_pages: 1,
  has_next: false,
  has_previous: false,
};
