import { useAtom } from 'jotai';
import { ChatTicket, EmailTicket, VoiceTicket } from '../../tickets/types';
import { InsightsTicketTableFilter } from '../types';
import { useState, useCallback } from 'react';
import { selectedTicketAtom } from '@/jotai/tickets';
import { SortOrder } from '../../dashboard/types';
import { insightsTicketFilterAtom } from '@/jotai/insights';

export const useInsightsTickets = () => {
  const [insightsTicketTableFilter, setInsightsTicketTableFilter] =
    useAtom(insightsTicketFilterAtom);

  const [selectedTicket, setSelectedTicket] = useAtom<
    ChatTicket | VoiceTicket | EmailTicket | null
  >(selectedTicketAtom);
  const [isSheetOpen, setIsSheetOpen] = useState(false);
  const [openDropdown, setOpenDropdown] = useState<string | null>(null);

  const handlePageChange = useCallback(
    (page: number) => {
      const newFilter = { ...insightsTicketTableFilter, page };
      setInsightsTicketTableFilter(newFilter);
    },
    [insightsTicketTableFilter],
  );

  const handleRowClick = useCallback((ticket: ChatTicket | VoiceTicket | EmailTicket) => {
    setSelectedTicket(ticket);
    setIsSheetOpen(true);
  }, []);

  const handleDropdownOpen = useCallback((dropdownName: string) => {
    setOpenDropdown(dropdownName);
  }, []);

  const handleDropdownClose = useCallback(() => {
    setOpenDropdown(null);
  }, []);

  const handleRowsPerPageChange = (value: number) => {
    setInsightsTicketTableFilter((prev) => ({
      ...prev,
      items_per_page: value,
      page: 1, // Reset to first page when changing rows per page
    }));
  };

  // Update the handleSortColumn function to correctly map column names to API fields
  const handleSortColumn = (field: string) => {
    // If clicking the same field, toggle direction
    if (insightsTicketTableFilter.sort_by === field) {
      const newDirection =
        insightsTicketTableFilter.sort_order === SortOrder.ASC ? SortOrder.DESC : SortOrder.ASC;
      const newFilter = {
        ...insightsTicketTableFilter,
        page: 1,
        sort_by: field,
        sort_order: newDirection,
      };

      // Type assertion for the entire filter object
      setInsightsTicketTableFilter(newFilter as InsightsTicketTableFilter);
    } else {
      // New field, default to DESC
      const newFilter = {
        ...insightsTicketTableFilter,
        page: 1,
        sort_by: field,
        sort_order: SortOrder.DESC,
      };

      // Type assertion for the entire filter object
      setInsightsTicketTableFilter(newFilter as InsightsTicketTableFilter);
    }
  };

  return {
    // State
    insightsTicketTableFilter,
    openDropdown,
    isSheetOpen,

    // Setters
    setIsSheetOpen,

    // Handlers
    handlePageChange,
    handleRowClick,
    handleDropdownOpen,
    handleDropdownClose,
    handleRowsPerPageChange,
    handleSortColumn,
  };
};
