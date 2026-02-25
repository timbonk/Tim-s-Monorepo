import { DEFAULT_TIMEZONE } from '@/utils/constants';
import {
  InsightsTicketTableFilter,
  PaginationInfo,
  SortBy,
  SortOrder,
  TicketMedium,
  TimePeriod,
} from './types';

/**
 * Default filter configuration for analytics queries
 */
export const DEFAULT_INSIGHTS_TABLE_FILTER: InsightsTicketTableFilter = {
  ticket_medium: TicketMedium.CHAT,
  sort_by: SortBy.CREATED_AT,
  sort_order: SortOrder.DESC,
  page: 1,
  items_per_page: 50,
  time_period: TimePeriod.TODAY,
  tz_str: DEFAULT_TIMEZONE,
  insight_id: undefined,
};

export const DEFAULT_INSIGHTS_TABLE_PAGINATION: PaginationInfo = {
  total: 0,
  total_unfiltered: 0,
  page: 1,
  items_per_page: 50,
  total_pages: 1,
  has_next: false,
  has_previous: false,
};
