import React, { useCallback, useMemo } from 'react';
import { DynamicTable } from '@/components/tables/DynamicTable';
import { TicketCell } from '../../tickets/components/tickets-table/components/ticket-cell';
import { Heading5 } from '@/components/typography/brand';
import { SearchX } from 'lucide-react';
import { stringToSentenceCase } from '@/lib/strings/stringToSentenceCase';
import { voiceTicketTableOrder } from '@/lists/tables/voice_ticket_table_order';
import { emailTicketTableOrder } from '@/lists/tables/email_ticket_table_order';
import { chatTicketTableOrder } from '@/lists/tables/chat_ticket_table_order';
import { InsightsTicketTableFilter, SortBy, SortOrder } from '../types';
import { VoiceTicket, ChatTicket, EmailTicket } from '../../tickets/types';

type Ticket = VoiceTicket | ChatTicket | EmailTicket;

interface InsightTicketsTableProps {
  tickets: Ticket[];
  isLoading: boolean;
  isFetching: boolean;
  pagination: {
    total: number;
    total_unfiltered: number;
    page: number;
    items_per_page: number;
    total_pages: number;
    has_next: boolean;
    has_previous: boolean;
  };
  sortBy: SortBy;
  sortOrder: SortOrder;
  onTicketClick: (ticket: Ticket, index: number) => void;
  onPageChange: (page: number) => void;
  onRowsPerPageChange: (rowsPerPage: number) => void;
  onSort: (field: string) => void;
  salesMode?: boolean;
}

export const InsightTicketsTable: React.FC<InsightTicketsTableProps> = ({
  tickets,
  isLoading,
  isFetching,
  pagination,
  sortBy,
  sortOrder,
  onTicketClick,
  onPageChange,
  onRowsPerPageChange,
  onSort,
  salesMode = false,
}) => {
  // Create a function to order the table columns based on ticket type
  const orderTableColumns = useCallback(() => {
    if (!tickets.length) return [];

    // Generic function to handle all ticket types
    const orderTicket = (ticket: Ticket, orderKeys: string[]) => {
      const orderedTicket: Record<string, unknown> = {};
      // Use type assertion to allow dynamic property access
      const ticketRecord = ticket as unknown as Record<string, unknown>;

      orderKeys.forEach((key) => {
        if (key.includes('.')) {
          // Handle nested properties
          const [parent, child] = key.split('.');
          const parentValue = ticketRecord[parent];
          if (
            parent in ticket &&
            parentValue &&
            typeof parentValue === 'object' &&
            child in (parentValue as Record<string, unknown>)
          ) {
            orderedTicket[key] = (parentValue as Record<string, unknown>)[child];
          } else {
            orderedTicket[key] = undefined; // Handle missing nested properties
          }
        } else if (key in ticket) {
          // Handle regular properties
          orderedTicket[key] = ticketRecord[key];
        }
      });
      return orderedTicket;
    };

    const firstTicket = tickets[0];

    // Check ticket type and apply appropriate ordering
    if ('call_id' in firstTicket) {
      // Voice ticket order
      return tickets.map((ticket) => orderTicket(ticket, voiceTicketTableOrder));
    } else if ('subject' in firstTicket) {
      // Email ticket order
      return tickets.map((ticket) => orderTicket(ticket, emailTicketTableOrder));
    } else {
      // Chat ticket order
      return tickets.map((ticket) => orderTicket(ticket, chatTicketTableOrder));
    }
  }, [tickets]);

  // Replace the original table with the ordered one
  const table = orderTableColumns();

  // Define columns for the DynamicTable
  const columns = useMemo(() => {
    if (!table.length) return [];

    return Object.keys(table[0]).map((key) => {
      const withoutPeriodPrefix = key.includes('.') ? key.substring(key.indexOf('.') + 1) : key;

      return {
        key,
        header: stringToSentenceCase(withoutPeriodPrefix),
      };
    });
  }, [table]);

  return (
    <div className="insights-tickets-table-wrapper">
      <style>{`
                .insights-tickets-table-wrapper div.sticky.top-0.bg-background {
                    background-color: hsl(var(--color-background-secondary)) !important;
                }
            `}</style>
      <DynamicTable
        data={table}
        columns={columns}
        headerMapping={{
          created_at: 'Created',
          duration_seconds: 'Duration',
          from_number: 'From',
          to_number: 'To',
          agent_name: 'Agent',
        }}
        copyableColumns={['agent_name', 'from_number', 'conversation_id']}
        primaryColumns={['agent_name', 'from_number', 'status', 'ticket_type', 'subject']}
        containerClassName="h-[720px]"
        CellComponent={TicketCell}
        isLoading={isLoading}
        isFetching={isFetching}
        onRowClick={(row, index) => onTicketClick(tickets[index], index)}
        headerSection={<Heading5 className="text-foreground mb-4">Associated tickets</Heading5>}
        pagination={
          pagination.total_pages > 1 && !salesMode
            ? {
                currentPage: pagination.page,
                totalPages: pagination.total_pages || 1,
                rowsPerPage: pagination.items_per_page || 50,
                onPageChange: onPageChange,
                onRowsPerPageChange: onRowsPerPageChange,
                totalFiltered: pagination.total,
                totalUnfiltered: pagination.total_unfiltered,
                entitySingular: 'ticket',
                entityPlural: 'tickets',
              }
            : null
        }
        emptyState={{
          header: 'No tickets found',
          description: 'There are no tickets related to this insight',
          icon: SearchX,
        }}
        sortField={sortBy}
        sortDirection={sortOrder}
        onSort={onSort}
      />
    </div>
  );
};
