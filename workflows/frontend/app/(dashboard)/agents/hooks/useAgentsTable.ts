import { useState, useCallback, useEffect } from 'react';
import { AgentFilter, SortBy, SortOrder } from '../types';
import { DEFAULT_AGENTS_TABLE_FILTER } from '../constants';
import { debounce } from 'lodash-es';
import { useSearchParams } from 'next/navigation';

export const useAgentsTable = () => {
  const searchParams = useSearchParams();

  // Use atom for filter state to persist across renders
  const [filter, setFilter] = useState<AgentFilter>(DEFAULT_AGENTS_TABLE_FILTER);
  const [isFetchingLocal, setIsFetchingLocal] = useState<boolean>(false);

  // Local state for search term
  const [searchTerm, setSearchTerm] = useState(
    searchParams.get('keywords')?.split(',').filter(Boolean)[0] || '',
  );

  // Debounced search function
  const debouncedSearch = useCallback(
    debounce((value: string) => {
      const newFilter = {
        ...filter,
        keywords: value.split(/\s+/).filter(Boolean),
        page: 1,
      };
      setFilter(newFilter);
      setIsFetchingLocal(false);
    }, 300),
    [setFilter, filter],
  );

  // Search handler
  const handleSearch = useCallback(
    (value: string) => {
      // Set loading state immediately for any search change
      setIsFetchingLocal(true);
      setSearchTerm(value);

      if (!value.trim()) {
        // For empty searches, immediately update filter and reset loading state
        const newFilter = {
          ...filter,
          keywords: [],
          page: 1,
        };
        setFilter(newFilter);
        setIsFetchingLocal(false); // Reset loading state immediately for empty searches
      } else {
        // For non-empty searches, use the debounced search
        debouncedSearch(value);
      }
    },
    [debouncedSearch, setFilter, filter],
  );

  // Pagination handler
  const handlePageChange = useCallback(
    (page: number) => {
      const newFilter = { ...filter, page };
      setFilter(newFilter);
    },
    [filter, setFilter],
  );

  // Clean up debounce on unmount
  useEffect(() => {
    return () => {
      debouncedSearch.cancel();
    };
  }, [debouncedSearch]);

  const handleSort = useCallback(
    (field: SortBy) => {
      const newFilter = {
        ...filter,
        page: 1,
        sort_by: field,
        sort_order:
          field === filter.sort_by
            ? (filter.sort_order as string) === (SortOrder.ASC as string)
              ? SortOrder.DESC
              : SortOrder.ASC
            : SortOrder.ASC,
      };

      // Type assertion for the entire filter object
      setFilter(newFilter as AgentFilter);
    },
    [filter, setFilter],
  );

  return {
    filter,
    searchTerm,
    isFetchingLocal,
    handleSearch,
    handlePageChange,
    handleSort,
  };
};
