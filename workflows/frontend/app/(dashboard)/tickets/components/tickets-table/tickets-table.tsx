'use client';

import { useRef, useEffect, useCallback, useMemo } from 'react';
import { SearchX, X } from 'lucide-react';
import Image from 'next/image';
import { useAtom, useAtomValue, useSetAtom } from 'jotai';
import { useAuthInfo } from '@propelauth/react';
import { useSearchParams, useRouter } from 'next/navigation';

import { Table, type TableColumn, type TableRecord } from '@/packages/ui/Table';
import { SortDirection } from '@/packages/utils';
import { PaginationWrapper } from '@/components/ui/pagination';

import { TicketSheet } from './components/ticket-sheet/index';
import {
  GlobalTicketFilter,
  SortBy,
  SortOrder,
  TicketFilter,
} from '@/app/(dashboard)/dashboard/types';
import { useTickets } from '../../hooks/useTicketsTable';
import { activeOrgAtom } from '@/jotai/auth';
import {
  selectedTicketAtom,
  selectedViewIdSyncAtom,
  ticketsTicketFilterAtom,
  selectedTicketSetIdAtom,
  trpcEnabledAtom,
  selectedTicketIndexAtom,
} from '@/jotai/tickets';
import { useTickets as useTicketsQuery, useTrpcTickets } from '../../page.state';
import { mapTicketListRow } from './components/ticket-sheet/trpc-types';
import { DEFAULT_PAGINATION } from '../../constants';
import { chatTicketTableOrder } from '@/lists/tables/chat_ticket_table_order';
import { voiceTicketTableOrder } from '@/lists/tables/voice_ticket_table_order';
import { emailTicketTableOrder } from '@/lists/tables/email_ticket_table_order';
import { TicketMedium, type Ticket } from '../../types';
import { globalTicketFilterAtom, salesModeAtom } from '@/jotai/dashboard';
import { pluralize } from '@/app/(dashboard)/agents/utils';
import { orgConfigsAtom } from '@/jotai/auth';
import { TicketCellContent } from './components/ticket-cell';
import { stringToSentenceCase } from '@/lib/strings/stringToSentenceCase';
import { filterTicketsByRole } from '../../utils/ticketFiltering';
import { getTicketsTableDefaults } from '@/lists/tables/ticketsTableDefaults';

export const TicketsTable = () => {
  const { handlePageChange, isSheetOpen, setIsSheetOpen, handleRowsPerPageChange, handleRowClick } =
    useTickets();
  const salesMode = useAtomValue(salesModeAtom);

  const isClosingRef = useRef(false);
  const autoOpenedTicketIdRef = useRef<string | null>(null);
  const previousUrlIdRef = useRef<string | null>(null);

  const searchParams = useSearchParams();
  const selectedTicketSetId = useAtomValue(selectedTicketSetIdAtom);
  const trpcEnabled = useAtomValue(trpcEnabledAtom);
  const useTableTrpc = trpcEnabled && selectedTicketSetId == null;

  const restResult = useTicketsQuery({ enabled: !useTableTrpc });
  const trpcResult = useTrpcTickets();

  const { data, isLoading, isFetching, refetch } = useTableTrpc
    ? {
        data: trpcResult.data
          ? {
              tickets: trpcResult.data.tickets.map(mapTicketListRow),
              additional_tickets: [],
              pagination: trpcResult.data.pagination,
            }
          : undefined,
        isLoading: trpcResult.isLoading,
        isFetching: trpcResult.isFetching,
        refetch: trpcResult.refetch,
      }
    : restResult;

  useEffect(() => {
    const callId = searchParams.get('call_id');
    const conversationId = searchParams.get('conversation_id');
    const currentUrlId = callId || conversationId;

    if (currentUrlId && previousUrlIdRef.current !== currentUrlId && !isClosingRef.current) {
      refetch();
    }

    previousUrlIdRef.current = currentUrlId;
  }, [searchParams, refetch]);

  const {
    tickets: originalTickets = [],
    additional_tickets: originalAdditionalTickets = [],
    pagination = DEFAULT_PAGINATION,
  } = data || {};

  const [ticketFilter, setTicketFilter] = useAtom<TicketFilter>(ticketsTicketFilterAtom);
  const globalTicketFilter = useAtomValue<GlobalTicketFilter>(globalTicketFilterAtom);

  const setTicketIndex = useSetAtom(selectedTicketIndexAtom);

  const orgConfigs = useAtomValue(orgConfigsAtom);
  const [selectedTicketsTableViewId, setSelectedTicketsTableViewId] =
    useAtom(selectedViewIdSyncAtom);
  const { userClass } = useAuthInfo();
  const activeOrg = useAtomValue(activeOrgAtom);

  const tickets = useMemo(() => {
    return filterTicketsByRole(originalTickets as Ticket[], userClass, activeOrg);
  }, [originalTickets, userClass, activeOrg]);

  const additional_tickets = useMemo(() => {
    return filterTicketsByRole(originalAdditionalTickets as Ticket[], userClass, activeOrg);
  }, [originalAdditionalTickets, userClass, activeOrg]);

  const router = useRouter();

  // Effect to handle tickets table view selection
  useEffect(() => {
    const availableTicketsTableViews =
      orgConfigs?.tickets_table_views?.filter(
        (view) => view.ticket_medium === globalTicketFilter.ticket_medium,
      ) || [];

    if (!availableTicketsTableViews.length) return;

    const params = new URLSearchParams(window.location.search);
    const viewFromUrl = params.get('view');
    const viewFromStorage = localStorage.getItem('tickets_table_view_id');

    let newViewId: string | undefined;

    if (viewFromUrl && availableTicketsTableViews.some((v) => v.id === viewFromUrl)) {
      newViewId = viewFromUrl;
    } else if (
      viewFromStorage &&
      availableTicketsTableViews.some((v) => v.id === viewFromStorage)
    ) {
      newViewId = viewFromStorage;
    } else {
      newViewId = availableTicketsTableViews[0].id;
    }

    if (newViewId && newViewId !== selectedTicketsTableViewId) {
      setSelectedTicketsTableViewId(newViewId);
      localStorage.setItem('tickets_table_view_id', newViewId);
    }
  }, [
    orgConfigs?.tickets_table_views,
    globalTicketFilter.ticket_medium,
    selectedTicketsTableViewId,
    setSelectedTicketsTableViewId,
  ]);

  useEffect(() => {
    if (selectedTicketsTableViewId && document.readyState === 'complete') {
      const params = new URLSearchParams(window.location.search);
      const currentView = params.get('view');

      if (!currentView) {
        params.set('view', selectedTicketsTableViewId);
        window.history.replaceState({}, '', `?${params.toString()}`);
      }
    }
  }, [selectedTicketsTableViewId]);

  useEffect(() => {
    const handleUrlChange = () => {
      const params = new URLSearchParams(window.location.search);
      const viewFromUrl = params.get('view');

      if (viewFromUrl && viewFromUrl !== selectedTicketsTableViewId) {
        const availableTicketsTableViews =
          orgConfigs?.tickets_table_views?.filter(
            (view) => view.ticket_medium === globalTicketFilter.ticket_medium,
          ) || [];

        if (availableTicketsTableViews.some((v) => v.id === viewFromUrl)) {
          setSelectedTicketsTableViewId(viewFromUrl);
          localStorage.setItem('tickets_table_view_id', viewFromUrl);
        }
      }
    };

    window.addEventListener('popstate', handleUrlChange);
    handleUrlChange();

    return () => {
      window.removeEventListener('popstate', handleUrlChange);
    };
  }, [
    selectedTicketsTableViewId,
    setSelectedTicketsTableViewId,
    orgConfigs?.tickets_table_views,
    globalTicketFilter.ticket_medium,
  ]);

  // Auto-open ticket sheet based on URL parameters
  useEffect(() => {
    if (isClosingRef.current) {
      isClosingRef.current = false;
      return;
    }

    if (!isLoading && !isFetching && tickets.length > 0) {
      const callId = searchParams.get('call_id');
      const conversationId = searchParams.get('conversation_id');

      if (callId && ticketFilter.ticket_medium === TicketMedium.VOICE) {
        let voiceTicket = [...tickets, ...additional_tickets].find(
          (ticket) => 'call_id' in ticket && ticket.call_id === callId,
        );

        if (voiceTicket && !isSheetOpen) {
          autoOpenedTicketIdRef.current = callId;
          handleRowClick(voiceTicket);
        }
      } else if (
        conversationId &&
        (ticketFilter.ticket_medium === TicketMedium.CHAT ||
          ticketFilter.ticket_medium === TicketMedium.EMAIL)
      ) {
        const chatOrEmailTicket = [...tickets, ...additional_tickets].find(
          (ticket) => 'conversation_id' in ticket && ticket.conversation_id === conversationId,
        );

        if (chatOrEmailTicket && !isSheetOpen) {
          autoOpenedTicketIdRef.current = conversationId;
          handleRowClick(chatOrEmailTicket);
        }
      }
    }
  }, [
    isLoading,
    isFetching,
    tickets,
    additional_tickets,
    searchParams,
    ticketFilter.ticket_medium,
    isSheetOpen,
    handleRowClick,
  ]);

  const defaults = useMemo(
    () => getTicketsTableDefaults(globalTicketFilter.ticket_medium),
    [globalTicketFilter.ticket_medium],
  );

  const computeIsSecondary = useCallback(
    (ticket: TableRecord) => {
      const environment = ticket.environment as string | undefined;
      const isNonProdEnvironment = environment && environment !== 'prod';
      const initValues = ticket.initialization_values as Record<string, unknown> | undefined;
      const isAmazonConnectSecondary = Boolean(
        orgConfigs?.is_amazon_connect &&
        initValues !== undefined &&
        (!initValues?.is_amazon_connect || initValues?.is_amazon_connect === 'false') &&
        !ticket.is_outbound,
      );
      const isHumanAgent = environment === 'human_agent';
      return !isHumanAgent && (isNonProdEnvironment || isAmazonConnectSecondary);
    },
    [orgConfigs?.is_amazon_connect],
  );

  const tableColumns: TableColumn<TableRecord>[] = useMemo(() => {
    const availableViews =
      orgConfigs?.tickets_table_views?.filter(
        (view) => view.ticket_medium === globalTicketFilter.ticket_medium,
      ) || [];

    let columnKeys: string[] = [];

    if (selectedTicketsTableViewId && availableViews.length > 0) {
      const selectedView = availableViews.find((v) => v.id === selectedTicketsTableViewId);
      if (selectedView) columnKeys = selectedView.columns;
    }

    if (!columnKeys.length && availableViews.length === 1) {
      columnKeys = availableViews[0].columns;
    }

    if (!columnKeys.length) {
      switch (globalTicketFilter.ticket_medium) {
        case TicketMedium.VOICE:
          columnKeys = voiceTicketTableOrder;
          break;
        case TicketMedium.EMAIL:
          columnKeys = emailTicketTableOrder;
          break;
        default:
          columnKeys = chatTicketTableOrder;
          break;
      }
    }

    const visibleKeys = columnKeys.filter(
      (k) => k !== 'initialization_values' && k !== 'environment',
    );

    // Determine primary columns
    let primaryCols: string[] = [];
    if (selectedTicketsTableViewId && availableViews.length > 0) {
      const selectedView = availableViews.find((v) => v.id === selectedTicketsTableViewId);
      if (selectedView?.primary_columns?.length) primaryCols = selectedView.primary_columns;
    } else if (availableViews.length === 1 && availableViews[0].primary_columns?.length) {
      primaryCols = availableViews[0].primary_columns;
    }
    if (!primaryCols.length) {
      primaryCols = defaults.primaryColumns;
    }

    return visibleKeys.map((key) => {
      const withoutPeriodPrefix = key.includes('.') ? key.substring(key.indexOf('.') + 1) : key;
      const title =
        (defaults.headerMapping as Record<string, string>)[key] ||
        stringToSentenceCase(withoutPeriodPrefix);
      const isCopyable = defaults.copyableColumns.includes(key);
      const isPrimary = primaryCols.includes(key);
      const isInternalLink = defaults.internalLinkColumns.includes(key);
      const isSortable = defaults.sortableColumns.includes(key);

      return {
        dataKey: key,
        title,
        sortable: isSortable,
        render: (value: unknown, row: TableRecord) => (
          <TicketCellContent
            value={value}
            cellKey={key}
            copyable={isCopyable}
            isPrimaryColumn={isPrimary}
            isInternalLink={isInternalLink}
            fullData={row}
            isSecondary={computeIsSecondary(row)}
          />
        ),
      };
    });
  }, [
    orgConfigs?.tickets_table_views,
    globalTicketFilter.ticket_medium,
    selectedTicketsTableViewId,
    defaults,
    computeIsSecondary,
  ]);

  const getTicketKey = useCallback((row: TableRecord): string => {
    const id = row.call_id || row.conversation_id || row.ticket_id;
    if (id) return String(id);
    return [row.created_at, row.agent_id, row.status, row.reason].filter(Boolean).join('-');
  }, []);

  const sortByValues = useMemo(() => new Set<string>(Object.values(SortBy)), []);

  const handleTableSort = useCallback(
    (field: keyof TableRecord, direction: SortDirection) => {
      const fieldStr = String(field);
      if (!sortByValues.has(fieldStr)) return;
      setTicketFilter((prev) => {
        const isNewSortField = prev.sort_by !== fieldStr;
        const nextDirection =
          isNewSortField && direction === SortDirection.ASC ? SortDirection.DESC : direction;
        return {
          ...prev,
          page: 1,
          sort_by: fieldStr as SortBy,
          sort_order: nextDirection === SortDirection.ASC ? SortOrder.ASC : SortOrder.DESC,
        };
      });
    },
    [setTicketFilter, sortByValues],
  );

  const renderHeaderSection = () => {
    if (
      ticketFilter.additional_conversation_ids == null ||
      ticketFilter.additional_conversation_ids.length === 0
    ) {
      return null;
    }
    return (
      <div className="flex items-center mb-2 gap-3 h-8">
        <div className="flex gap-2">
          <div className="items-center rounded-full pl-2 pr-2 py-1 text-xs bg-violet-500/40 text-primary flex gap-1.5 font-medium shadow-sm border border-violet-500/30">
            <Image src="/iconWhite.png" alt="Atlas" width={12} height={12} className="opacity-90" />
            <span>
              Atlas · {ticketFilter.additional_conversation_ids.length}{' '}
              {pluralize(ticketFilter.additional_conversation_ids.length, 'ticket')}
            </span>
            <button
              onClick={() => {
                setTicketFilter((prev) => ({
                  ...prev,
                  additional_conversation_ids: [],
                  conversation_ids: [],
                  page: 1,
                }));
              }}
              className="ml-0.5 hover:bg-violet-500/60 rounded-full p-0.5 transition-colors"
              aria-label="Clear Atlas filter"
            >
              <X className="h-3 w-3" />
            </button>
          </div>
        </div>
      </div>
    );
  };

  return (
    <>
      {renderHeaderSection()}
      <Table<TableRecord>
        data={tickets as unknown as TableRecord[]}
        rowKey={getTicketKey}
        columns={tableColumns}
        loading={isLoading || isFetching}
        onRowClick={(item) => {
          const key = getTicketKey(item);
          const index = (tickets as unknown as TableRecord[]).findIndex(
            (t) => getTicketKey(t) === key,
          );
          if (index >= 0) {
            handleRowClick(tickets[index]);
            setTicketIndex(index);
          }
        }}
        sortField={ticketFilter.sort_by}
        sortDirection={
          ticketFilter.sort_order === SortOrder.ASC ? SortDirection.ASC : SortDirection.DESC
        }
        onSort={handleTableSort}
        emptyContent={
          <div className="flex flex-col items-center justify-center gap-2 py-16">
            <SearchX className="h-8 w-8 text-muted-foreground" />
            <p className="text-sm font-medium">No results found</p>
            <p className="text-xs text-muted-foreground">
              Try adjusting your search or filter terms
            </p>
          </div>
        }
        pagination={
          <PaginationWrapper
            currentPage={ticketFilter.page}
            totalPages={pagination.total_pages || 1}
            totalFiltered={pagination.total}
            totalUnfiltered={
              'total_unfiltered' in pagination ? (pagination.total_unfiltered as number) : undefined
            }
            onPageChange={handlePageChange}
            rowsPerPage={pagination.items_per_page}
            onRowsPerPageChange={handleRowsPerPageChange}
            hideCount={salesMode}
            entitySingular="ticket"
            entityPlural="tickets"
          />
        }
      />
      <TicketSheet
        isOpen={isSheetOpen}
        onClose={() => {
          isClosingRef.current = true;
          setTicketIndex(null);
          setIsSheetOpen(false);

          const params = new URLSearchParams(searchParams.toString());
          params.delete('call_id');
          params.delete('conversation_id');
          router.replace(`?${params.toString()}`, { scroll: false });
        }}
        pagination={{
          currentPage: ticketFilter.page,
          totalPages: pagination.total_pages || 1,
          onPageChange: handlePageChange,
          rowsPerPage: pagination.items_per_page,
        }}
        ticketIndexAtom={selectedTicketIndexAtom}
        ticketAtom={selectedTicketAtom}
        tickets={tickets}
      />
    </>
  );
};
