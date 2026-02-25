'use client';

import { useState, useCallback, useMemo, useEffect } from 'react';
import {
  useGetAllQATickets,
  useDeleteQATicket,
  useGetQAAttributes,
  useAutoAssignQATickets,
} from './page.state';
import { SearchX } from 'lucide-react';
import PageContainer from '@/components/containers/PageContainer';
import PageHeader from '@/components/typography/PageHeader';
import { DynamicTable } from '@/components/tables/DynamicTable';
import { SearchBar } from '../tickets/components/SearchBar';
import { stringToSentenceCase } from '@/lib/strings/stringToSentenceCase';
import { AuthRole } from '@/types/auth';
import { withProtectedRoute } from '@/hooks/auth/withProtectedRoute';
import { QATicket } from './types';
import useIsMemberRole from '@/hooks/auth/useIsMemberRole';
import useIsUserInGiga from '@/hooks/auth/useIsGigaEmployee';
import DeleteQATicketDialog from './components/delete-qa-ticket-dialog';
import { useAtom, useAtomValue, useSetAtom } from 'jotai';
import { globalTicketFilterAtom } from '@/jotai/dashboard';
import { QAFilterPanel } from './components/qa-filter-panel';
import { GlobalTicketFilter } from '../dashboard/types';
import FilterDropdown from '@/components/ui/FilterDropdown';
import { orgConfigsAtom } from '@/jotai/auth';
import { TicketMedium } from '../tickets/types';
import { QATicketCell } from './components/qa-ticket-cell';
import { TicketSheet } from '../tickets/components/tickets-table/components/ticket-sheet';
import { selectedTicketAtom, selectedTicketIndexAtom } from '@/jotai/tickets';
import { ChatTicket, VoiceTicket, EmailTicket } from '../tickets/types';
import { qaTicketFilterAtom } from '@/jotai/qa';
import { QATicketFilters, QASortField, QASortOrder } from './types';
import { Button } from '@/components/ui/button';
import { AutoAssignDialog } from './components/auto-assign-dialog';
import { useAuthInfo } from '@propelauth/react';

enum ModalType {
  NONE,
  EDIT,
  DELETE,
}

const columnConfig: Record<
  string,
  { width?: string; isHidden?: boolean; isAdditionalRow?: boolean }
> = {
  ticket_id: { width: '150px' },
  agent_name: { width: '200px' },
  reviewer_name: { width: '200px' },
  priority: { width: '200px' },
  status: { width: '200px' },
  summary: { width: '300px' },
  call_notes: { width: '300px' },
  review_comments: { width: '300px' },
  actions: { width: '80px', isHidden: true },
};

const QAPage: React.FC = () => {
  const isMember = useIsMemberRole();
  const isInGiga = useIsUserInGiga();
  const [searchQuery, setSearchQuery] = useState('');
  const [selectedQATicket, setSelectedQATicket] = useState<QATicket | null>(null);
  const [activeModal, setActiveModal] = useState<ModalType>(ModalType.NONE);
  const [openDropdown, setOpenDropdown] = useState<string | null>(null);
  const [isSheetOpen, setIsSheetOpen] = useState(false);
  const [isAutoAssignOpen, setAutoAssignOpen] = useState(false);

  // Use atoms for filter state and ticket selection
  const [qaTicketFilter, setQATicketFilter] = useAtom(qaTicketFilterAtom);
  const [globalTicketFilter, setGlobalTicketFilter] = useAtom(globalTicketFilterAtom);
  const orgConfigs = useAtomValue(orgConfigsAtom);
  const setSelectedTicket = useSetAtom(selectedTicketAtom);
  const setTicketIndex = useSetAtom(selectedTicketIndexAtom);

  // Determine available ticket mediums from org config
  const availableTicketMediums = orgConfigs?.ticket_mediums || [];

  // Memoize combined filters to match query key in useGetAllQATickets
  const combinedFilters = useMemo(
    () => ({
      ...qaTicketFilter,
      ticket_medium: globalTicketFilter.ticket_medium,
      keyword: searchQuery,
      // If user is not in Giga, only show non-Giga-only tickets
      // If user is in Giga, show all tickets (no filter applied)
      ...(isInGiga ? {} : { is_giga_only: false }),
    }),
    [qaTicketFilter, globalTicketFilter.ticket_medium, searchQuery, isInGiga],
  );

  // Get data with automatic filtering based on user role
  const { data: qaTicketsData, isLoading } = useGetAllQATickets(combinedFilters);
  const { data: qaAttributes } = useGetQAAttributes(globalTicketFilter.ticket_medium);
  const deleteQATicket = useDeleteQATicket();
  const autoAssignMutation = useAutoAssignQATickets();

  // Auto-close the Populate QA dialog once tickets are successfully created
  useEffect(() => {
    if (autoAssignMutation.isSuccess) {
      setAutoAssignOpen(false);
    }
  }, [autoAssignMutation.isSuccess]);

  const handleCloseDialog = useCallback(() => {
    setActiveModal(ModalType.NONE);
    setSelectedQATicket(null);
  }, []);

  const handleSearchChange = (value: string) => {
    setSearchQuery(value);
    setQATicketFilter((prev: QATicketFilters) => ({ ...prev, keyword: value, page: 1 }));
  };

  const handlePageChange = (page: number) => {
    setQATicketFilter((prev: QATicketFilters) => ({ ...prev, page }));
  };

  const handleDropdownOpen = (dropdownId: string) => {
    setOpenDropdown(dropdownId);
  };

  const handleDropdownClose = () => {
    setOpenDropdown(null);
  };

  // Handle sorting
  const handleSort = useCallback(
    (field: string) => {
      setQATicketFilter((prev: QATicketFilters) => {
        const currentSortBy = prev.sort_by;
        const currentSortOrder = prev.sort_order;

        // If clicking the same field, toggle sort order
        if (currentSortBy === field) {
          return {
            ...prev,
            sort_order: currentSortOrder === QASortOrder.ASC ? QASortOrder.DESC : QASortOrder.ASC,
            page: 1, // Reset to first page when sorting
          };
        }

        // If clicking a different field, set it as sort field with default desc order
        return {
          ...prev,
          sort_by: field,
          sort_order: QASortOrder.DESC,
          page: 1, // Reset to first page when sorting
        };
      });
    },
    [setQATicketFilter],
  );

  const handleDeleteConfirm = useCallback(() => {
    if (selectedQATicket) {
      deleteQATicket.mutate(selectedQATicket.id, {
        onSuccess: () => {
          handleCloseDialog();
        },
      });
    }
  }, [selectedQATicket, deleteQATicket, handleCloseDialog]);

  // Extract actual tickets from QA tickets for the ticket sheet
  const actualTickets = useMemo(() => {
    if (!qaTicketsData?.qa_tickets?.length) return [];

    return qaTicketsData.qa_tickets
      .map((qaTicket) => qaTicket.ticket_data)
      .filter((ticketData) => ticketData != null) as (ChatTicket | VoiceTicket | EmailTicket)[];
  }, [qaTicketsData?.qa_tickets]);

  // Handle row click to open ticket sheet
  const handleRowClick = useCallback(
    (row: any, index: number) => {
      const qaTicket = row.originalData as QATicket;
      const actualTicket = qaTicket.ticket_data;

      if (actualTicket) {
        setSelectedTicket(actualTicket);
        setTicketIndex(index);
        setIsSheetOpen(true);
      }
    },
    [setSelectedTicket, setTicketIndex],
  );

  const table = useMemo(() => {
    if (!qaTicketsData?.qa_tickets?.length) return [];

    return qaTicketsData.qa_tickets.map((qaTicket, index) => {
      const agentName =
        qaAttributes?.agents.find((agent) => agent.agent_template_id === qaTicket.agent_template_id)
          ?.agent_name || 'Unknown Agent';

      const baseData = {
        ticket_id: qaTicket.ticket_id,
        agent_name: agentName,
        reviewer_name: qaTicket.reviewer_name,
        priority: qaTicket.priority,
        status: qaTicket.status,
        summary: qaTicket?.ticket_data?.session_analysis?.summary || '',
        call_notes: qaTicket?.call_notes || '',
        review_comments: qaTicket?.review_comments || '',
        created_at: qaTicket.created_at,
        originalData: qaTicket,
      };

      // Only add actions if not a member
      if (!isMember) {
        return {
          ...baseData,
          actions: {
            onView: (e: React.MouseEvent) => {
              e.stopPropagation();
              if (qaTicket.ticket_data) {
                setSelectedTicket(qaTicket.ticket_data);
                setTicketIndex(index);
                setIsSheetOpen(true);
              }
            },
            onDelete: (e: React.MouseEvent) => {
              e.stopPropagation();
              setSelectedQATicket(qaTicket);
              setActiveModal(ModalType.DELETE);
            },
            viewText: 'View ticket',
            deleteText: 'Delete',
          },
        };
      }

      return baseData;
    });
  }, [qaTicketsData?.qa_tickets, qaAttributes?.agents, isMember]);

  const columns = useMemo(
    () =>
      table.length
        ? Object.keys(table[0])
            .filter((key) => key !== 'originalData')
            .map((key) => ({
              key,
              header: stringToSentenceCase(key),
              ...(columnConfig[key] || {}),
            }))
        : [],
    [table],
  );

  // ------------------------------------------------------------------
  // Dynamic rows-per-page calculation based on viewport height
  // ------------------------------------------------------------------
  const calculateRowsPerPage = useCallback(() => {
    const vh = typeof window !== 'undefined' ? window.innerHeight : 900;
    if (vh >= 1200) return 25;
    if (vh >= 1000) return 20;
    if (vh >= 800) return 15;
    return 10;
  }, []);

  // Set initial rows per page and update on resize
  useEffect(() => {
    const updateRows = () => {
      const rows = calculateRowsPerPage();
      setQATicketFilter((prev: QATicketFilters) => {
        if (prev.items_per_page === rows) return prev;
        return { ...prev, items_per_page: rows };
      });
    };

    updateRows();
    window.addEventListener('resize', updateRows);
    return () => window.removeEventListener('resize', updateRows);
  }, [calculateRowsPerPage, setQATicketFilter]);

  const { userClass, loading: authLoading } = useAuthInfo();
  const currentUserId = userClass?.userId;

  return (
    <PageContainer>
      <div className="flex flex-col overflow-hidden" style={{ height: 'calc(100vh - 32px)' }}>
        <DynamicTable
          data={table}
          columns={columns}
          headerMapping={{
            created_at: 'Created',
            ticket_id: 'Ticket ID',
            agent_name: 'Agent',
            reviewer_name: 'Reviewer',
          }}
          sortableColumns={[
            QASortField.REVIEWER_NAME,
            QASortField.PRIORITY,
            QASortField.STATUS,
            QASortField.CREATED_AT,
          ]}
          sortField={qaTicketFilter.sort_by || null}
          sortDirection={qaTicketFilter.sort_order || QASortOrder.DESC}
          onSort={handleSort}
          CellComponent={(props) => (
            <QATicketCell
              {...props}
              fullData={table[props.rowIndex]?.originalData || table[props.rowIndex]}
              combinedFilters={combinedFilters}
            />
          )}
          copyableColumns={['ticket_id', 'agent_name', 'reviewer_name']}
          primaryColumns={[
            'reviewer_name',
            'priority',
            'status',
            'summary',
            'call_notes',
            'review_comments',
          ]}
          isLoading={isLoading || !qaTicketsData}
          isFetching={false}
          emptyState={{
            header: 'No QA tickets found',
            description: 'Try adjusting your search terms or filters.',
            icon: SearchX,
          }}
          onRowClick={handleRowClick}
          headerSection={
            <div>
              <PageHeader title={'Manual Quality Assurance (Beta)'} />
              <div className="flex justify-between items-center mt-4 mb-2">
                <div className="flex items-center gap-4">
                  <div className="min-w-[300px]">
                    <SearchBar
                      value={searchQuery}
                      onChange={handleSearchChange}
                      onSearch={() => {}}
                      placeholder={'Search ticket ID...'}
                    />
                  </div>

                  {/* Assign tickets Button */}
                  <Button size="sm" onClick={() => setAutoAssignOpen(true)}>
                    Assign tickets
                  </Button>
                </div>

                {/* Filters on the right side */}
                <div className="flex items-center gap-2">
                  {/* Medium Filter */}
                  {availableTicketMediums?.length > 1 && (
                    <FilterDropdown
                      label="Medium"
                      options={availableTicketMediums}
                      selectedOptions={[globalTicketFilter.ticket_medium]}
                      onOptionToggle={(ticketMedium) => {
                        // Only update the global filter if the medium is different
                        if (globalTicketFilter.ticket_medium !== ticketMedium) {
                          setGlobalTicketFilter((prevState: GlobalTicketFilter) => ({
                            ...prevState,
                            ticket_medium: ticketMedium as TicketMedium,
                          }));
                        }
                      }}
                      allowMultiple={false}
                      selectAllOption={false}
                      openDropdown={openDropdown}
                      handleDropdownOpen={handleDropdownOpen}
                      handleDropdownClose={handleDropdownClose}
                      loading={isLoading}
                      showSelectedValue={true}
                      showSearch={false}
                      onlyOption={availableTicketMediums?.length === 1}
                      triggerClassName="px-3"
                    />
                  )}

                  {/* Agents Filter */}
                  {qaAttributes?.agents && qaAttributes.agents.length > 0 && (
                    <FilterDropdown
                      label="Agent name"
                      options={qaAttributes.agents.map((agent) => ({
                        label: agent.agent_name,
                        value: agent.agent_template_id,
                      }))}
                      selectedOptions={
                        qaTicketFilter.agent_template_id
                          ? Array.isArray(qaTicketFilter.agent_template_id)
                            ? qaTicketFilter.agent_template_id
                            : [qaTicketFilter.agent_template_id]
                          : []
                      }
                      onOptionToggle={(agentId) =>
                        setQATicketFilter((prev: QATicketFilters) => {
                          const currentAgent = prev.agent_template_id;

                          // Handle array values
                          if (Array.isArray(currentAgent)) {
                            const newAgents = currentAgent.includes(agentId)
                              ? currentAgent.filter((id) => id !== agentId)
                              : [...currentAgent, agentId];
                            return {
                              ...prev,
                              agent_template_id: newAgents.length > 0 ? newAgents : undefined,
                              page: 1,
                            };
                          }

                          // Handle single values
                          if (currentAgent === agentId) {
                            return {
                              ...prev,
                              agent_template_id: undefined,
                              page: 1,
                            };
                          }

                          return {
                            ...prev,
                            agent_template_id: agentId,
                            page: 1,
                          };
                        })
                      }
                      allowMultiple={false}
                      selectAllOption={false}
                      openDropdown={openDropdown}
                      handleDropdownOpen={handleDropdownOpen}
                      handleDropdownClose={handleDropdownClose}
                      loading={isLoading}
                      showSelectedValue={true}
                      showSearch={true}
                      triggerClassName="px-3"
                    />
                  )}

                  {/* Assigned to me toggle */}
                  <Button
                    size="sm"
                    variant={qaTicketFilter.reviewer_id === currentUserId ? 'default' : 'outline'}
                    disabled={!currentUserId || authLoading}
                    onClick={() =>
                      setQATicketFilter((prev: QATicketFilters) => {
                        if (!currentUserId) return prev;
                        const newReviewerId =
                          prev.reviewer_id === currentUserId ? undefined : currentUserId;
                        return {
                          ...prev,
                          reviewer_id: newReviewerId,
                          page: 1,
                        };
                      })
                    }
                  >
                    Assigned to me
                  </Button>

                  {/* Filter Panel */}
                  <QAFilterPanel qaAttributes={qaAttributes || null} isLoading={isLoading} />
                </div>
              </div>
            </div>
          }
          pagination={{
            currentPage: qaTicketFilter.page || 1,
            totalPages: qaTicketsData?.pagination?.total_pages || 1,
            rowsPerPage: qaTicketFilter.items_per_page || 10,
            onPageChange: handlePageChange,
            onRowsPerPageChange: (rows) =>
              setQATicketFilter((prev: QATicketFilters) => ({
                ...prev,
                items_per_page: rows,
              })),
            totalFiltered: qaTicketsData?.pagination?.total || 0,
            entitySingular: 'ticket',
            entityPlural: 'tickets',
          }}
          tableContainerClassName="rounded-md overflow-x-auto flex-1"
          stickyHeader={false}
        />
      </div>

      {/* Regular Ticket Sheet */}
      <TicketSheet
        isOpen={isSheetOpen}
        onClose={() => {
          setIsSheetOpen(false);
          setSelectedTicket(null);
          setTicketIndex(null);
        }}
        pagination={{
          currentPage: qaTicketFilter.page || 1,
          totalPages: qaTicketsData?.pagination?.total_pages || 1,
          onPageChange: handlePageChange,
          rowsPerPage: qaTicketFilter.items_per_page || 10,
        }}
        ticketIndexAtom={selectedTicketIndexAtom}
        ticketAtom={selectedTicketAtom}
        tickets={actualTickets}
      />

      {/* Delete Confirmation Dialog */}
      <DeleteQATicketDialog
        qaTicket={selectedQATicket}
        isOpen={activeModal === ModalType.DELETE}
        onClose={handleCloseDialog}
        onConfirm={handleDeleteConfirm}
        isLoading={deleteQATicket.isPending}
      />

      {/* Auto Assign Dialog */}
      <AutoAssignDialog
        isOpen={isAutoAssignOpen}
        onClose={() => setAutoAssignOpen(false)}
        onSubmit={(payload) => autoAssignMutation.mutate(payload)}
        isLoading={autoAssignMutation.isPending}
      />
    </PageContainer>
  );
};

export default withProtectedRoute(QAPage, AuthRole.MEMBER);
