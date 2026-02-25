'use client';

import { useCallback, useMemo, useState } from 'react';
import AnimatedEmptyState from '@/components/cards/emptyCards/animatedEmptyCards';
import CodeBlocksEmptyDisplayCards from '@/components/cards/emptyCards/animatedEmptyCards/codeBlocksEmptyDisplayCards';
import { withProtectedRoute } from '@/hooks/auth/withProtectedRoute';
import { AuthRole } from '@/types/auth';
import { Plus, SearchX } from 'lucide-react';
import { stringToSentenceCase } from '@/lib/strings/stringToSentenceCase';
import { useSharedCodeTemplates, DEFAULT_CODE_BLOCKS_FILTER } from './page.state';
import type { SharedCodeTemplate } from './types';
import { CODE_KIND_LABELS } from './constants';
import { Button as UIButton } from '@/packages/ui/Button';
import CreateSharedCodeTemplateDialog from './components/dialogs/create-template-dialog';
import { useRouter } from 'next/navigation';
import { Table, type TableColumn } from '@/packages/ui/Table';
import { TicketCellContent } from '../tickets/components/tickets-table/components/ticket-cell';
import { ToolbarSearch } from '../tickets/components/tickets-toolbar/ToolbarSearch';
import CodeIcon from '@/app/components/icons/nucleo/outline/code';
import { PaginationWrapper } from '@/components/ui/pagination';

type CodeBlockTableRow = {
  id: string;
  name: string;
  kind: string;
  updated_at: string;
  active: string;
};

const PageHeaderLabel = () => (
  <div className="flex h-7 shrink-0 items-center gap-1.5 overflow-hidden rounded-lg py-1.5 pl-1 pr-1.5">
    <div className="flex size-5 items-center justify-center rounded-md">
      <CodeIcon className="size-3 text-[#202020]" width={12} height={12} />
    </div>
    <span className="whitespace-nowrap text-xs font-medium leading-4 text-[#202020]">
      Code blocks
    </span>
  </div>
);

const CodeBlocksPage = () => {
  const [searchQuery, setSearchQuery] = useState<string>('');
  const [page, setPage] = useState<number>(DEFAULT_CODE_BLOCKS_FILTER.page);
  const [rowsPerPage] = useState<number>(DEFAULT_CODE_BLOCKS_FILTER.items_per_page);
  const [isCreateOpen, setIsCreateOpen] = useState(false);
  const router = useRouter();

  const { data, isLoading } = useSharedCodeTemplates({
    page,
    items_per_page: rowsPerPage,
    search: searchQuery,
  });

  const templates = data?.results || [];

  const handleSearchChange = useCallback((value: string) => {
    setSearchQuery(value);
    setPage(1);
  }, []);

  const tableRows = useMemo<CodeBlockTableRow[]>(() => {
    return (templates as SharedCodeTemplate[]).map((t) => {
      const kindLabel =
        CODE_KIND_LABELS[t.kind] || stringToSentenceCase((t.kind as string).replace(/_/g, ' '));
      return {
        id: t.id,
        name: t.name,
        kind: kindLabel,
        updated_at: t.updated_at,
        active: t.is_active ? 'Active' : 'Inactive',
      };
    });
  }, [templates]);

  const columns = useMemo<TableColumn<CodeBlockTableRow>[]>(() => {
    return [
      {
        dataKey: 'name',
        title: 'Name',
        width: '40%',
        render: (value, row) => (
          <TicketCellContent value={value} cellKey="name" copyable isPrimaryColumn fullData={row} />
        ),
      },
      {
        dataKey: 'kind',
        title: 'Kind',
        width: '20%',
        render: (value) => (
          <span className="text-xs leading-4 text-secondary">{String(value)}</span>
        ),
      },
      {
        dataKey: 'updated_at',
        title: 'Last Updated',
        width: '20%',
        render: (value, row) => (
          <TicketCellContent value={value} cellKey="updated_at" fullData={row} />
        ),
      },
      {
        dataKey: 'active',
        title: 'Status',
        width: '10%',
        render: (value) => {
          const status = String(value);
          const dotColor = status === 'Active' ? 'bg-green-500' : 'bg-gray-400';
          return (
            <span className="inline-flex items-center gap-2 text-xs leading-4 text-primary">
              <span className={`h-2 w-2 shrink-0 rounded-full ${dotColor}`} />
              {status}
            </span>
          );
        },
      },
    ];
  }, []);

  const handleRowClick = useCallback(
    (row: CodeBlockTableRow) => {
      if (row.id) router.push(`/code_blocks/${row.id}`);
    },
    [router],
  );

  const isInitialLoad = isLoading || !data;
  const isNoCodeBlocksState = !isInitialLoad && (data?.results?.length || 0) === 0 && !searchQuery;

  return (
    <div className="h-full min-h-0">
      <div className="flex h-full min-h-0 flex-col overflow-hidden bg-background">
        <div className="flex h-12 w-full items-center gap-2 border-b border-b-black/[0.09] p-2">
          <PageHeaderLabel />
          <div className="min-w-0 flex-1">
            <ToolbarSearch
              value={searchQuery}
              onChange={handleSearchChange}
              placeholder="Search code blocks"
            />
          </div>
          <div className="shrink-0">
            <UIButton
              className="h-7"
              size="sm"
              leftIcon={<Plus />}
              onClick={() => setIsCreateOpen(true)}
            >
              Create code block
            </UIButton>
          </div>
        </div>
        <div className="min-h-0 flex-1 px-2 pt-2">
          <Table<CodeBlockTableRow>
            data={tableRows}
            rowKey="id"
            columns={columns}
            loading={isInitialLoad}
            onRowClick={handleRowClick}
            emptyContent={
              isNoCodeBlocksState ? (
                <AnimatedEmptyState
                  displayCards={<CodeBlocksEmptyDisplayCards />}
                  title="You don't have any code templates yet"
                  description="Create reusable code and attach it across agents and workflows"
                  actionButton={
                    <UIButton size="sm" leftIcon={<Plus />} onClick={() => setIsCreateOpen(true)}>
                      Create code block
                    </UIButton>
                  }
                />
              ) : (
                <div className="flex flex-col items-center justify-center gap-2 py-16">
                  <SearchX className="h-8 w-8 text-muted-foreground" />
                  <p className="text-sm font-medium">No results found</p>
                  <p className="text-xs text-muted-foreground">Try adjusting your search terms</p>
                </div>
              )
            }
            pagination={
              !isNoCodeBlocksState ? (
                <PaginationWrapper
                  currentPage={data?.pagination?.page || 1}
                  totalPages={data?.pagination?.pages || 1}
                  rowsPerPage={data?.pagination?.items_per_page || rowsPerPage}
                  onPageChange={(p) => setPage(p)}
                  onRowsPerPageChange={() => {}}
                  totalFiltered={data?.pagination?.total ?? tableRows.length}
                  entitySingular="code block"
                  entityPlural="code blocks"
                />
              ) : undefined
            }
          />
        </div>
      </div>
      <CreateSharedCodeTemplateDialog
        isOpen={isCreateOpen}
        onClose={() => setIsCreateOpen(false)}
      />
    </div>
  );
};

export default withProtectedRoute(CodeBlocksPage, AuthRole.MEMBER);
