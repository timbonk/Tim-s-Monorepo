'use client';

import { CreateAgentModal } from './components/agent-table/components/create-agent-modal';
import AgentEmptyDisplayCards from '@/components/cards/emptyCards/animatedEmptyCards/agentEmptyDisplayCards';
import { useAgentsTable } from './hooks/useAgentsTable';
import { useAgents, useDeleteAgent } from './page.state';
import { type MouseEvent, useEffect, useState, useMemo, useCallback } from 'react';
import Sparkle2Icon from '@/app/components/icons/nucleo/outline/sparkle-2';
import { ToolbarSearch } from '../tickets/components/tickets-toolbar/ToolbarSearch';
import { TicketCellContent } from '../tickets/components/tickets-table/components/ticket-cell';
import { SearchX } from 'lucide-react';
import { toast } from 'sonner';
import { useRouter } from 'next/navigation';
import { APP_ROUTES } from '@/app/routes';
import { AgentDetailFiles, AgentDetailFolders, SortBy } from './types';
import AnimatedEmptyState from '@/components/cards/emptyCards/animatedEmptyCards';
import { AuthRole } from '@/types/auth';
import { withProtectedRoute } from '@/hooks/auth/withProtectedRoute';
import useIsMemberRole from '@/hooks/auth/useIsMemberRole';
import { useSetSidebarBackState } from '@/jotai/navigation';
import { PaginationWrapper } from '@/components/ui/pagination';
import { SortDirection } from '@/packages/utils';
import { Table, type TableColumn } from '@/packages/ui/Table';

type AgentTableRow = {
  id: string;
  name: string;
  type: string;
  updated_at: number;
  draft_agent_id: string;
  live_agent_id: string;
  actions?: string;
};

const AgentsNewPage = () => {
  const router = useRouter();
  const isMember = useIsMemberRole();

  const { filter, searchTerm, isFetchingLocal, handleSearch, handlePageChange, handleSort } =
    useAgentsTable();
  const { data, isLoading, isFetching } = useAgents(filter);
  const deleteAgentMutation = useDeleteAgent();
  const [searchQuery, setSearchQuery] = useState(searchTerm || '');
  const [isDeletingAgent, setIsDeletingAgent] = useState(false);
  const [sortField, setSortField] = useState<keyof AgentTableRow>();
  const [sortDirection, setSortDirection] = useState<SortDirection>(SortDirection.DESC);

  const setSidebarBackState = useSetSidebarBackState();

  useEffect(() => {
    if (searchTerm !== searchQuery) {
      setSearchQuery(searchTerm || '');
    }
  }, [searchQuery, searchTerm]);

  const handleSearchChange = (value: string) => {
    setSearchQuery(value);
    handleSearch(value);
  };

  const handleDeleteAgent = useCallback(
    async (agentId: string, event: MouseEvent) => {
      event.stopPropagation();
      setIsDeletingAgent(true);
      try {
        await deleteAgentMutation.mutateAsync(agentId);
        toast.success('Agent deleted successfully');
      } catch (error) {
        toast.error('Failed to delete agent');
      } finally {
        setIsDeletingAgent(false);
      }
    },
    [deleteAgentMutation],
  );

  const handleAgentClick = (agent: AgentTableRow) => {
    setSidebarBackState();
    router.push(
      APP_ROUTES.AGENTS.DETAIL.TAB(
        AgentDetailFolders.POLICIES + '_' + AgentDetailFiles.RULES,
        agent.live_agent_id || agent.draft_agent_id,
      ),
    );
  };

  // Format the agents data for the table
  const tableRows = useMemo<AgentTableRow[]>(() => {
    if (!data?.agent_templates?.length) return [];

    return data.agent_templates.map((agent) => ({
      id: agent.id,
      name: agent.name,
      type: agent.agent_type,
      updated_at: agent.updated_at,
      draft_agent_id: agent.draft_agent_id,
      live_agent_id: agent.live_agent_id,
      ...(isMember ? {} : { actions: agent.id }),
    }));
  }, [data?.agent_templates, isMember]);

  const columns = useMemo<TableColumn<AgentTableRow>[]>(() => {
    const nextColumns: TableColumn<AgentTableRow>[] = [
      {
        dataKey: 'name',
        title: 'Name',
        width: '35%',
        sortable: true,
        render: (value, row) => (
          <TicketCellContent value={value} cellKey="name" copyable isPrimaryColumn fullData={row} />
        ),
      },
      {
        dataKey: 'type',
        title: 'Agent Type',
        width: '20%',
        sortable: true,
        render: (value, row) => <TicketCellContent value={value} cellKey="type" fullData={row} />,
      },
      {
        dataKey: 'updated_at',
        title: 'Last Updated',
        width: '15%',
        sortable: true,
        render: (value, row) => (
          <TicketCellContent value={value} cellKey="updated_at" fullData={row} />
        ),
      },
    ];

    if (!isMember) {
      nextColumns.push({
        dataKey: 'actions',
        title: '',
        width: '10%',
        render: (_value, row) => (
          <TicketCellContent
            value={{
              agentId: row.id,
              onDelete: (event: MouseEvent) => handleDeleteAgent(row.id, event),
            }}
            cellKey="actions"
            fullData={row}
          />
        ),
      });
    }

    return nextColumns;
  }, [handleDeleteAgent, isMember]);

  const handleSortColumn = (field: keyof AgentTableRow, direction: SortDirection) => {
    const fieldMapping: Partial<Record<keyof AgentTableRow, SortBy>> = {
      name: SortBy.NAME,
      type: SortBy.AGENT_TYPE,
      updated_at: SortBy.UPDATED_AT,
    };

    const mappedField = fieldMapping[field];
    if (!mappedField) return;

    setSortField(field);
    setSortDirection(direction);
    handleSort(mappedField);
  };

  const isNoAgentsState =
    data?.agent_templates?.length === 0 && (filter?.keywords?.length ?? 0) === 0;

  return (
    <div className="h-full min-h-0">
      <div className="flex h-full min-h-0 flex-col overflow-hidden bg-background">
        <div className="flex h-12 w-full items-center gap-2 border-b border-b-black/[0.09] p-2">
          <div className="flex h-7 shrink-0 items-center gap-1.5 overflow-hidden rounded-lg py-1.5 pl-1 pr-1.5">
            <div className="flex size-5 items-center justify-center rounded-md">
              <Sparkle2Icon className="size-3 text-[#202020]" width={12} height={12} />
            </div>
            <span className="whitespace-nowrap text-xs font-medium leading-4 text-[#202020]">
              Agents
            </span>
          </div>
          <div className="flex-1 min-w-0">
            <ToolbarSearch
              value={searchQuery}
              onChange={handleSearchChange}
              placeholder="Search agents"
            />
          </div>
          <div className="shrink-0">
            <CreateAgentModal />
          </div>
        </div>
        <div className="min-h-0 flex-1 px-2 pt-2">
          <Table<AgentTableRow>
            data={tableRows}
            rowKey="id"
            columns={columns}
            loading={isLoading || isFetching || isFetchingLocal || isDeletingAgent || !data}
            onRowClick={handleAgentClick}
            sortField={sortField}
            sortDirection={sortDirection}
            onSort={handleSortColumn}
            emptyContent={
              isNoAgentsState ? (
                <NoAgentsState />
              ) : (
                <div className="flex flex-col items-center justify-center gap-2 py-16">
                  <SearchX className="h-8 w-8 text-muted-foreground" />
                  <p className="text-sm font-medium">No results found</p>
                  <p className="text-xs text-muted-foreground">
                    Try adjusting your search or filter terms
                  </p>
                </div>
              )
            }
            pagination={
              !isNoAgentsState ? (
                <PaginationWrapper
                  currentPage={data?.pagination?.page || 1}
                  totalPages={data?.pagination?.total_pages || 1}
                  rowsPerPage={data?.pagination?.items_per_page || 50}
                  totalFiltered={data?.pagination?.total ?? tableRows.length}
                  onPageChange={handlePageChange}
                  onRowsPerPageChange={() => {}}
                  entitySingular="agent"
                  entityPlural="agents"
                />
              ) : undefined
            }
          />
        </div>
      </div>
    </div>
  );
};

const NoAgentsState = () => {
  return (
    <AnimatedEmptyState
      displayCards={<AgentEmptyDisplayCards />}
      title="You don't have any agents yet"
      actionButton={<CreateAgentModal />}
    />
  );
};

export default withProtectedRoute(AgentsNewPage, AuthRole.MEMBER);
