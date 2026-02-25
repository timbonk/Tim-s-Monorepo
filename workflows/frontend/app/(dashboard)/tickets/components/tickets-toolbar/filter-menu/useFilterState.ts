import { useState, useMemo, useCallback, useEffect } from 'react';
import { TicketMedium } from '../../../types';
import type { FilterCategory, FilterSection } from '../filter-shared/types';
import { useTicketFilterCore } from '../filter-shared/useTicketFilterCore';

// Note (albert): Most of these search configurations should come from the backend
const REQUIRE_NON_EMPTY_OPTIONS = new Set<string>([
  'environments',
  'ticket_types',
  'status',
  'resolution_statuses',
  'agents',
  'experiment_ids',
  'versions',
  'groups',
  'reasons',
  'sentiments',
  'hallucination_severity',
  'intents',
  'sub_intents',
  'tags',
  'to_numbers',
  'api_names',
  'api_statuses',
  'repeat_sessions',
  'sms_success',
  'languages',
]);

const REQUIRE_FILTER_DATA = new Set<string>([
  'dwr_results',
  'dwr_capture_methods',
  'has_human_transcript',
  'is_outbound',
  'duration_range',
]);

export function useFilterState() {
  const core = useTicketFilterCore();
  const {
    filters,
    isFiltersLoading,
    globalTicketFilter,
    isInGiga,
    allSections,
    viewFilterFields,
    getOptionsForCategory,
  } = core;

  const [isOpen, setIsOpen] = useState(false);
  const [searchQuery, setSearchQuery] = useState('');

  const isCategoryVisible = useCallback(
    (category: FilterCategory) => {
      if (category.filterKey.startsWith('custom_fields.')) return true;
      if (viewFilterFields.has(category.filterKey)) return false;

      if (
        category.filterKey === 'is_outbound' &&
        globalTicketFilter.ticket_medium !== TicketMedium.VOICE
      ) {
        return false;
      }

      if (category.filterKey === 'hallucination_severity' && !isInGiga) {
        return false;
      }

      if (REQUIRE_FILTER_DATA.has(category.filterKey) && (!filters || isFiltersLoading)) {
        return false;
      }

      if (
        REQUIRE_NON_EMPTY_OPTIONS.has(category.filterKey) &&
        getOptionsForCategory(category).length === 0
      ) {
        return false;
      }

      return true;
    },
    [
      viewFilterFields,
      globalTicketFilter.ticket_medium,
      isInGiga,
      filters,
      isFiltersLoading,
      getOptionsForCategory,
    ],
  );

  const visibleSections = useMemo((): FilterSection[] => {
    return allSections
      .map((section) => ({
        ...section,
        categories: section.categories.filter((category) => isCategoryVisible(category)),
      }))
      .filter((section) => section.categories.length > 0);
  }, [allSections, isCategoryVisible]);

  const filteredSections = useMemo(() => {
    if (!searchQuery.trim()) return visibleSections;
    const q = searchQuery.toLowerCase();
    return visibleSections
      .map((section) => ({
        ...section,
        categories: section.categories.filter(
          (cat) => cat.label.toLowerCase().includes(q) || section.label.toLowerCase().includes(q),
        ),
      }))
      .filter((section) => section.categories.length > 0);
  }, [visibleSections, searchQuery]);

  useEffect(() => {
    if (!isOpen) setSearchQuery('');
  }, [isOpen]);

  return {
    isOpen,
    setIsOpen,
    searchQuery,
    setSearchQuery,
    filteredSections,
    ticketFilter: core.ticketFilter,
    getOptionsForCategory: core.getOptionsForCategory,
    getSelectedValues: core.getSelectedValues,
    handleToggle: core.handleToggle,
    handleSelectAll: core.handleSelectAll,
    handleCustomFieldChange: core.handleCustomFieldChange,
    handleDurationChange: core.handleDurationChange,
  };
}
