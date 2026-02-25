'use client';

import { useEffect, useMemo, useState, useCallback } from 'react';
import { DynamicTable } from '@/components/tables/DynamicTable';
import { useTickets as useTicketsQuery } from '../../tickets/page.state';
import { TicketSheet } from '../../tickets/components/tickets-table/components/ticket-sheet';
import { TicketCell } from '../../tickets/components/tickets-table/components/ticket-cell';
import { stringToSentenceCase } from '@/lib/strings/stringToSentenceCase';
import { TicketMedium } from '../../tickets/types';
import { useAtom, useAtomValue, useSetAtom } from 'jotai';
import {
  selectedTicketAtom,
  selectedTicketIndexAtom,
  ticketsTicketFilterAtom,
} from '@/jotai/tickets';
import { globalTicketFilterAtom, salesModeAtom } from '@/jotai/dashboard';
import { voiceTicketTableOrder } from '@/lists/tables/voice_ticket_table_order';
import { chatTicketTableOrder } from '@/lists/tables/chat_ticket_table_order';
import { SearchX } from 'lucide-react';
import { QAFlagType, QA_FLAG_FILTER_MAPPING } from '../constants';

interface FilterableTicketsTableProps {
  flagType?: QAFlagType;
}

/**
 * Modular tickets table component that can be prefiltered
 * Reuses existing tickets table infrastructure with config-based filtering
 */
export const FilterableTicketsTable: React.FC<FilterableTicketsTableProps> = ({ flagType }) => {
  const [isSheetOpen, setIsSheetOpen] = useState(false);
  const [ticketFilter, setTicketFilter] = useAtom(ticketsTicketFilterAtom);
  const globalTicketFilter = useAtomValue(globalTicketFilterAtom);
  const setSelectedTicket = useSetAtom(selectedTicketAtom);
  const setTicketIndex = useSetAtom(selectedTicketIndexAtom);
  const salesMode = useAtomValue(salesModeAtom);

  // Apply flag-specific filters to the ticket query using config mapping
  useEffect(() => {
    if (!flagType) return;

    setTicketFilter((prev) => {
      // Get filter mapping for this flag type
      const filterMapping = QA_FLAG_FILTER_MAPPING[flagType];

      if (!filterMapping || Object.keys(filterMapping).length === 0) {
        return { ...prev, page: 1 };
      }

      // Clear all QA-specific filters first, then apply the new ones
      return {
        ...prev,
        page: 1,
        dwr_results: undefined,
        hallucination_severity: [],
        sentiments: [],
        reasons: [],
        tags: [],
        high_latency: undefined,
        ...filterMapping, // Apply mapped filters
      };
    });

    // Cleanup: Only clear QA-specific filters if this component was the one that set them
    return () => {
      // Only clear filters if we're unmounting or changing to a different flag type
      // This prevents clearing user-applied filters from other components
      if (flagType) {
        setTicketFilter((prev) => ({
          ...prev,
          dwr_results: undefined,
          hallucination_severity: [],
          sentiments: [],
          reasons: [],
          tags: [],
          high_latency: undefined,
        }));
      }
    };
  }, [flagType, setTicketFilter]);

  // Fetch tickets using the same query as main tickets page
  const { data, isLoading } = useTicketsQuery();
  const { tickets = [], pagination } = data || {};

  // Get column definitions based on ticket medium
  const columns = useMemo(() => {
    const columnIds =
      globalTicketFilter.ticket_medium === TicketMedium.VOICE
        ? voiceTicketTableOrder
        : chatTicketTableOrder;

    // Convert string array to column objects that DynamicTable expects
    return columnIds.map((colId) => ({
      key: colId,
      header: stringToSentenceCase(colId.replace(/\./g, ' ')),
    }));
  }, [globalTicketFilter.ticket_medium]);

  // Transform tickets into table format
  const table = useMemo(() => {
    return tickets.map((ticket) => {
      const row: Record<string, any> = {};

      columns.forEach((col) => {
        // Handle nested properties like "session_analysis.sentiment"
        if (col.key.includes('.')) {
          const parts = col.key.split('.');
          let value: any = ticket;
          for (const part of parts) {
            value = value?.[part];
          }
          row[col.key] = value;
        } else {
          row[col.key] = ticket[col.key as keyof typeof ticket];
        }
      });

      return {
        ...row,
        originalData: ticket,
      };
    });
  }, [tickets, columns]);

  const handleRowClick = useCallback(
    (row: any, index: number) => {
      const ticket = row.originalData;
      setSelectedTicket(ticket);
      setTicketIndex(index);
      setIsSheetOpen(true);
    },
    [setSelectedTicket, setTicketIndex],
  );

  const handlePageChange = useCallback(
    (page: number) => {
      setTicketFilter((prev) => ({ ...prev, page }));
    },
    [setTicketFilter],
  );

  const handleRowsPerPageChange = useCallback(
    (rowsPerPage: number) => {
      setTicketFilter((prev) => ({ ...prev, items_per_page: rowsPerPage, page: 1 }));
    },
    [setTicketFilter],
  );

  return (
    <div className="h-full flex flex-col">
      <DynamicTable
        columns={columns}
        data={table}
        onRowClick={handleRowClick}
        CellComponent={TicketCell}
        pagination={{
          currentPage: ticketFilter.page || 1,
          totalPages: pagination?.total_pages || 1,
          onPageChange: handlePageChange,
          rowsPerPage: ticketFilter.items_per_page || 10,
          onRowsPerPageChange: handleRowsPerPageChange,
          totalFiltered: pagination?.total,
          totalUnfiltered: pagination?.total_unfiltered,
          hideCount: salesMode,
          entitySingular: 'ticket',
          entityPlural: 'tickets',
        }}
        isLoading={isLoading}
        isFetching={false}
        emptyState={{
          header: 'No tickets found',
          description: 'No tickets match this filter criteria in the selected time range',
          icon: SearchX,
        }}
        stickyHeader={false}
      />

      <TicketSheet
        isOpen={isSheetOpen}
        onClose={() => {
          setIsSheetOpen(false);
          setSelectedTicket(null);
          setTicketIndex(null);
        }}
        pagination={{
          currentPage: ticketFilter.page || 1,
          totalPages: pagination?.total_pages || 1,
          onPageChange: handlePageChange,
          rowsPerPage: ticketFilter.items_per_page || 10,
        }}
        ticketIndexAtom={selectedTicketIndexAtom}
        ticketAtom={selectedTicketAtom}
        tickets={tickets}
      />
    </div>
  );
};
