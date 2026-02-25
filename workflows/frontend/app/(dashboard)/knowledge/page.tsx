'use client';

import { KnowledgeBase } from './types';
import { APP_ROUTES } from '@/app/routes';
import { useRouter } from 'next/navigation';
import { useKnowledgeBases, useDeleteKnowledgeBase } from './page.state';
import { CreateKnowledgeBaseModal } from './components/knowledge-base-create-modal/knowledge-base-create-modal';
import { SearchX } from 'lucide-react';
import AnimatedEmptyState from '@/components/cards/emptyCards/animatedEmptyCards';
import KnowledgeBaseEmptyDisplayCards from '@/components/cards/emptyCards/animatedEmptyCards/knowledgeBaseEmptyDisplayCards';
import { useState, useMemo, useCallback, useEffect } from 'react';
import { AuthRole } from '@/types/auth';
import { withProtectedRoute } from '@/hooks/auth/withProtectedRoute';
import { toast } from 'sonner';
import useIsMemberRole from '@/hooks/auth/useIsMemberRole';
import { Table, type TableColumn } from '@/packages/ui/Table';
import { TicketCellContent } from '../tickets/components/tickets-table/components/ticket-cell';
import { ToolbarSearch } from '../tickets/components/tickets-toolbar/ToolbarSearch';
import BookOpen2Icon from '@/app/components/icons/nucleo/outline/book-open-2';
import { PaginationWrapper } from '@/components/ui/pagination';

type KnowledgeBaseTableRow = {
  id: string;
  name: string;
  document_count: string;
  description: string;
  created_at: number;
  updated_at: number;
  actions?: string;
};

const ROWS_PER_PAGE = 50;

const KnowledgeBaseHomePage = () => {
  const router = useRouter();
  const isMember = useIsMemberRole();
  const { data: knowledgeBases, isLoading } = useKnowledgeBases();
  const { mutateAsync: deleteKnowledgeBaseMutation } = useDeleteKnowledgeBase();
  const [searchQuery, setSearchQuery] = useState('');
  const [currentPage, setCurrentPage] = useState(1);

  const filteredKnowledgeBases = useMemo(() => {
    if (!knowledgeBases || !searchQuery.trim()) return knowledgeBases;
    return knowledgeBases.filter((kb) => kb.name.toLowerCase().includes(searchQuery.toLowerCase()));
  }, [knowledgeBases, searchQuery]);

  function NoKnowledgeBaseState() {
    return (
      <AnimatedEmptyState
        displayCards={<KnowledgeBaseEmptyDisplayCards />}
        title="No knowledge bases yet"
        description="Create your first knowledge base to enhance your agents with external information"
        actionButton={<CreateKnowledgeBaseModal />}
      />
    );
  }

  const handleKnowledgeBaseClick = useCallback(
    (row: KnowledgeBaseTableRow) => {
      router.push(APP_ROUTES.KNOWLEDGE.DETAIL(row.id));
    },
    [router],
  );

  const handleDeleteKnowledgeBase = useCallback(
    async (kbId: string, e: React.MouseEvent) => {
      e.stopPropagation();
      try {
        if (isMember) return;
        await deleteKnowledgeBaseMutation(kbId);
        toast.success('Knowledge base deleted successfully');
      } catch (error) {
        toast.error('Failed to delete knowledge base');
      }
    },
    [deleteKnowledgeBaseMutation, isMember],
  );

  const tableRows = useMemo<KnowledgeBaseTableRow[]>(() => {
    if (!filteredKnowledgeBases?.length) return [];
    return filteredKnowledgeBases.map((kb) => ({
      id: kb.id,
      name: kb.name,
      document_count: kb.document_count.toString(),
      description: kb.description || '-',
      created_at: kb.created_at,
      updated_at: kb.updated_at,
      ...(isMember ? {} : { actions: kb.id }),
    }));
  }, [filteredKnowledgeBases, isMember]);

  const totalPages = useMemo(
    () => Math.max(1, Math.ceil(tableRows.length / ROWS_PER_PAGE)),
    [tableRows.length],
  );

  useEffect(() => {
    setCurrentPage((prev) => Math.min(prev, totalPages));
  }, [totalPages]);

  const paginatedRows = useMemo(() => {
    const start = (currentPage - 1) * ROWS_PER_PAGE;
    return tableRows.slice(start, start + ROWS_PER_PAGE);
  }, [currentPage, tableRows]);

  const handleSearchChange = useCallback((value: string) => {
    setSearchQuery(value);
    setCurrentPage(1);
  }, []);

  const columns = useMemo<TableColumn<KnowledgeBaseTableRow>[]>(() => {
    const base: TableColumn<KnowledgeBaseTableRow>[] = [
      {
        dataKey: 'name',
        title: 'Name',
        width: '25%',
        render: (value, row) => (
          <TicketCellContent value={value} cellKey="name" copyable isPrimaryColumn fullData={row} />
        ),
      },
      {
        dataKey: 'document_count',
        title: 'Documents',
        width: '15%',
        render: (value) => <span className="text-xs leading-4 text-primary">{String(value)}</span>,
      },
      {
        dataKey: 'description',
        title: 'Description',
        width: '35%',
        render: (value) => {
          const desc = String(value || '');
          return desc && desc !== '-' ? (
            <span className="truncate text-xs leading-4 text-secondary">{desc}</span>
          ) : (
            <span className="text-xs leading-4 text-placeholder">-</span>
          );
        },
      },
      {
        dataKey: 'created_at',
        title: 'Created',
        width: '15%',
        render: (value, row) => (
          <TicketCellContent value={value} cellKey="created_at" fullData={row} />
        ),
      },
      {
        dataKey: 'updated_at',
        title: 'Last Updated',
        width: '15%',
        render: (value, row) => (
          <TicketCellContent value={value} cellKey="updated_at" fullData={row} />
        ),
      },
    ];

    if (!isMember) {
      base.push({
        dataKey: 'actions',
        title: '',
        width: '80px',
        render: (_value, row) => (
          <TicketCellContent
            value={{
              actionId: row.id,
              onDelete: (e: React.MouseEvent) => handleDeleteKnowledgeBase(row.id, e),
            }}
            cellKey="actions"
            fullData={row}
          />
        ),
      });
    }

    return base;
  }, [isMember, handleDeleteKnowledgeBase]);

  const isNoKnowledgeBaseState = !isLoading && (!knowledgeBases || knowledgeBases.length === 0);
  const isTableLoading = isLoading || !knowledgeBases;

  return (
    <div className="h-full min-h-0">
      <div className="flex h-full min-h-0 flex-col overflow-hidden bg-background">
        <div className="flex h-12 w-full items-center gap-2 border-b border-b-black/[0.09] p-2">
          <div className="flex h-7 shrink-0 items-center gap-1.5 overflow-hidden rounded-lg py-1.5 pl-1 pr-1.5">
            <div className="flex size-5 items-center justify-center rounded-md">
              <BookOpen2Icon className="size-3 text-[#202020]" width={12} height={12} />
            </div>
            <span className="whitespace-nowrap text-xs font-medium leading-4 text-[#202020]">
              Knowledge base
            </span>
          </div>
          <div className="min-w-0 flex-1">
            <ToolbarSearch
              value={searchQuery}
              onChange={handleSearchChange}
              placeholder="Search knowledge bases"
            />
          </div>
          <div className="shrink-0">
            <CreateKnowledgeBaseModal />
          </div>
        </div>
        <div className="min-h-0 flex-1 px-2 pt-2">
          <Table<KnowledgeBaseTableRow>
            data={paginatedRows}
            rowKey="id"
            columns={columns}
            loading={isTableLoading}
            onRowClick={handleKnowledgeBaseClick}
            emptyContent={
              isNoKnowledgeBaseState ? (
                <NoKnowledgeBaseState />
              ) : (
                <div className="flex flex-col items-center justify-center gap-2 py-16">
                  <SearchX className="h-8 w-8 text-muted-foreground" />
                  <p className="text-sm font-medium">No results found</p>
                  <p className="text-xs text-muted-foreground">Try adjusting your search terms</p>
                </div>
              )
            }
            pagination={
              !isNoKnowledgeBaseState ? (
                <PaginationWrapper
                  currentPage={currentPage}
                  totalPages={totalPages}
                  rowsPerPage={ROWS_PER_PAGE}
                  totalFiltered={tableRows.length}
                  onPageChange={(page) => {
                    setCurrentPage(Math.min(Math.max(1, page), totalPages));
                  }}
                  onRowsPerPageChange={() => {}}
                  entitySingular="knowledge base"
                  entityPlural="knowledge bases"
                />
              ) : undefined
            }
          />
        </div>
      </div>
    </div>
  );
};

export default withProtectedRoute(KnowledgeBaseHomePage, AuthRole.MEMBER);
