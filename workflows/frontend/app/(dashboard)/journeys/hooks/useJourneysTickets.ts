import { useState } from 'react';
import { useAtom, useSetAtom } from 'jotai';
import { journeysTicketFilterAtom, selectedJourneysTableTicketAtom } from '@/jotai/journeys';
import { SortBy, SortOrder, JourneysTicketTableFilter } from '../types';

export const useJourneysTickets = () => {
  const [isSheetOpen, setIsSheetOpen] = useState(false);
  const [openDropdown, setOpenDropdown] = useState<string | null>(null);
  const [journeysTicketTableFilter, setJourneysTicketTableFilter] =
    useAtom(journeysTicketFilterAtom);
  const setSelectedJourneyTicket = useSetAtom(selectedJourneysTableTicketAtom);

  const handleDropdownOpen = (dropdownId: string) => {
    setOpenDropdown(dropdownId);
  };

  const handleDropdownClose = () => {
    setOpenDropdown(null);
  };

  const handleRowClick = (ticket: any) => {
    setSelectedJourneyTicket(ticket);
    setIsSheetOpen(true);
  };

  const handleRowsPerPageChange = (newRowsPerPage: number) => {
    setJourneysTicketTableFilter((prev: JourneysTicketTableFilter) => ({
      ...prev,
      items_per_page: newRowsPerPage,
      page: 1, // Reset to first page when changing rows per page
    }));
  };

  const handleSortColumn = (field: string) => {
    setJourneysTicketTableFilter((prev: JourneysTicketTableFilter) => ({
      ...prev,
      sort_by: field as SortBy,
      sort_order:
        prev.sort_by === field && prev.sort_order === SortOrder.ASC
          ? SortOrder.DESC
          : SortOrder.ASC,
    }));
  };

  return {
    isSheetOpen,
    openDropdown,
    handleDropdownClose,
    handleDropdownOpen,
    setIsSheetOpen,
    handleRowsPerPageChange,
    handleRowClick,
    handleSortColumn,
  };
};
