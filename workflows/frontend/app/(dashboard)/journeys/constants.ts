import { PaginationInfo, JourneyStep } from './types';

export const DEFAULT_JOURNEYS_TABLE_PAGINATION: PaginationInfo = {
  total: 0,
  total_unfiltered: 0,
  page: 1,
  items_per_page: 50,
  total_pages: 1,
  has_next: false,
  has_previous: false,
};

/**
 * Available journey steps for sankey chart analysis
 */
export const AVAILABLE_JOURNEY_STEPS: JourneyStep[] = [
  { value: 'intent', label: 'Intent' },
  { value: 'sub_intents', label: 'Sub Intents' },
  { value: 'tag', label: 'Tag' },
  { value: 'reason', label: 'Reason' },
  { value: 'resolution_status', label: 'Resolution Status' },
  { value: 'status', label: 'Status' },
  { value: 'sentiment', label: 'Sentiment' },
];

/**
 * Default selected journey steps
 */
export const DEFAULT_JOURNEY_STEPS = ['intent', 'tag', 'resolution_status'];
