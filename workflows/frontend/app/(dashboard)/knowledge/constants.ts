import { SearchMode, SortField, SortDirection } from './types';

export const DOCUMENTS_TABLE = {
  SORT_FIELD: 'title' as SortField,
  SORT_DIRECTION: 'desc' as SortDirection,
  SEARCH_MODE: 'doc' as SearchMode,
  SEARCH_DEBOUNCE_MS: 300,
  INITIAL_PAGINATION: {
    total: 0,
    total_unfiltered: 0,
    page: 1,
    items_per_page: 50,
    total_pages: 0,
    has_next: false,
    has_previous: false,
  },
} as const;
