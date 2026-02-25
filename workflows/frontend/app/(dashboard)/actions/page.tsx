'use client';

import { LLMActionTemplateSummary } from './types';
import { Button } from '@/components/ui/button';
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from '@/components/ui/dialog';
import { Input } from '@/components/ui/input';
import { Textarea } from '@/components/ui/textarea';
import { isSnakeCase } from '@/lib/strings/isSnakeCase';
import { Button as UIButton } from '@/packages/ui/Button';
import { Plus, SearchX } from 'lucide-react';
import { useRouter } from 'next/dist/client/components/navigation';
import { useState, useMemo, useCallback } from 'react';
import { toast } from 'sonner';
import { useTemplates, useCreateTemplate, useDeleteTemplate } from './page.state';
import { ACTIONS_API_ROUTE } from '@/constants/apis.ts/internal-routes/routes';
import AnimatedEmptyState from '@/components/cards/emptyCards/animatedEmptyCards';
import ActionsEmptyDisplayCards from '@/components/cards/emptyCards/animatedEmptyCards/actionsEmptyDisplayCards';
import { AuthRole } from '@/types/auth';
import { withProtectedRoute } from '@/hooks/auth/withProtectedRoute';
import useIsMemberRole from '@/hooks/auth/useIsMemberRole';
import { Table, type TableColumn } from '@/packages/ui/Table';
import { TicketCellContent } from '../tickets/components/tickets-table/components/ticket-cell';
import { ToolbarSearch } from '../tickets/components/tickets-toolbar/ToolbarSearch';
import CubeIcon from '@/app/components/icons/nucleo/outline/cube';
import { PaginationWrapper } from '@/components/ui/pagination';

type APITableRow = {
  id: string;
  name: string;
  status: string;
  description: string;
  updated_at: number;
  actions?: string;
};

const ROWS_PER_PAGE = 50;

const getStatusFromTemplate = (template: LLMActionTemplateSummary): string => {
  if (template.versions_count > 0) return 'LIVE';
  return 'DRAFT';
};

const APIPage = () => {
  const router = useRouter();
  const isMember = useIsMemberRole();

  const { data: templates, isLoading } = useTemplates();
  const { mutateAsync: createTemplateMutation } = useCreateTemplate();
  const { mutateAsync: deleteTemplateMutation } = useDeleteTemplate();
  const [searchQuery, setSearchQuery] = useState('');
  const [currentPage, setCurrentPage] = useState(1);
  const [showCreateDialog, setShowCreateDialog] = useState(false);
  const [createName, setCreateName] = useState('');
  const [createDescription, setCreateDescription] = useState('');
  const [isCreating, setIsCreating] = useState(false);

  const filteredTemplates = useMemo(() => {
    if (!Array.isArray(templates)) return [];
    if (!searchQuery) return templates;
    return templates.filter((template) =>
      template.name.toLowerCase().includes(searchQuery.toLowerCase()),
    );
  }, [templates, searchQuery]);

  function handleCreateAction() {
    setCreateName('');
    setCreateDescription('');
    setShowCreateDialog(true);
  }

  async function handleConfirmCreate() {
    if (!createName.trim()) return;
    if (!isSnakeCase(createName.trim())) {
      toast.warning('API name must be in snake_case format');
      return;
    }
    setIsCreating(true);
    try {
      const newTemplate = await createTemplateMutation({
        name: createName.trim(),
        description: createDescription.trim(),
      });
      setShowCreateDialog(false);
      router.push(`/${ACTIONS_API_ROUTE}/${newTemplate.id}`);
    } catch (error) {
      toast.error(error instanceof Error ? error.message : 'Failed to create API');
    } finally {
      setIsCreating(false);
    }
  }

  const handleDeleteAction = useCallback(
    async (templateId: string, e: React.MouseEvent) => {
      e.stopPropagation();
      try {
        await deleteTemplateMutation(templateId);
        toast.success('API deleted successfully');
      } catch (error) {
        toast.error(error instanceof Error ? error.message : 'Failed to delete API');
      }
    },
    [deleteTemplateMutation],
  );

  const handleActionClick = useCallback(
    (row: APITableRow) => {
      router.push(`/${ACTIONS_API_ROUTE}/${row.id}`);
    },
    [router],
  );

  const handleSearchChange = useCallback((value: string) => {
    setSearchQuery(value);
    setCurrentPage(1);
  }, []);

  const tableRows = useMemo<APITableRow[]>(() => {
    return filteredTemplates.map((template) => ({
      id: template.id,
      name: template.name,
      status: getStatusFromTemplate(template),
      description: template.description,
      updated_at: template.updated_at,
      ...(isMember ? {} : { actions: template.id }),
    }));
  }, [filteredTemplates, isMember]);

  const totalPages = useMemo(
    () => Math.max(1, Math.ceil(tableRows.length / ROWS_PER_PAGE)),
    [tableRows.length],
  );

  const effectivePage = Math.min(currentPage, totalPages);

  const paginatedRows = useMemo(() => {
    const start = (effectivePage - 1) * ROWS_PER_PAGE;
    return tableRows.slice(start, start + ROWS_PER_PAGE);
  }, [effectivePage, tableRows]);

  const columns = useMemo<TableColumn<APITableRow>[]>(() => {
    const base: TableColumn<APITableRow>[] = [
      {
        dataKey: 'name',
        title: 'Name',
        width: '25%',
        render: (value, row) => (
          <TicketCellContent value={value} cellKey="name" copyable isPrimaryColumn fullData={row} />
        ),
      },
      {
        dataKey: 'status',
        title: 'Status',
        width: '160px',
        render: (value) => {
          const status = String(value || '').toLowerCase();
          let dotColor = 'bg-gray-400';
          if (status === 'live') dotColor = 'bg-green-500';
          else if (status === 'draft') dotColor = 'bg-blue-500';
          else if (status === 'pending' || status === 'processing') dotColor = 'bg-yellow-500';
          const label = String(value || '')
            .split('_')
            .map((w) => w.charAt(0).toUpperCase() + w.slice(1).toLowerCase())
            .join(' ');
          return (
            <span className="inline-flex items-center gap-2 text-xs leading-4 text-primary">
              <span className={`h-2 w-2 shrink-0 rounded-full ${dotColor}`} />
              {label}
            </span>
          );
        },
      },
      {
        dataKey: 'description',
        title: 'Description',
        width: '45%',
        render: (value) => {
          const desc = String(value || '');
          return desc ? (
            <span className="truncate text-xs leading-4 text-secondary">{desc}</span>
          ) : (
            <span className="text-xs leading-4 text-placeholder">-</span>
          );
        },
      },
      {
        dataKey: 'updated_at',
        title: 'Last Updated',
        width: '160px',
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
              onDelete: (e: React.MouseEvent) => handleDeleteAction(row.id, e),
            }}
            cellKey="actions"
            fullData={row}
          />
        ),
      });
    }

    return base;
  }, [isMember, handleDeleteAction]);

  function NoActionsState() {
    return (
      <AnimatedEmptyState
        displayCards={<ActionsEmptyDisplayCards />}
        title="No APIs yet"
        description="Create your first API to enable your agents to interact with any private or public endpoint"
        actionButton={
          <UIButton size="sm" leftIcon={<Plus />} onClick={handleCreateAction} disabled={isMember}>
            Create API
          </UIButton>
        }
      />
    );
  }

  const isNoActionsState =
    templates?.length === 0 && filteredTemplates.length === 0 && !searchQuery;

  return (
    <div className="h-full min-h-0">
      <div className="flex h-full min-h-0 flex-col overflow-hidden bg-background">
        <div className="flex h-12 w-full items-center gap-2 border-b border-b-black/[0.09] p-2">
          <div className="flex h-7 shrink-0 items-center gap-1.5 overflow-hidden rounded-lg py-1.5 pl-1 pr-1.5">
            <div className="flex size-5 items-center justify-center rounded-md">
              <CubeIcon className="size-3 text-[#202020]" width={12} height={12} />
            </div>
            <span className="whitespace-nowrap text-xs font-medium leading-4 text-[#202020]">
              APIs
            </span>
          </div>
          <div className="min-w-0 flex-1">
            <ToolbarSearch
              value={searchQuery}
              onChange={handleSearchChange}
              placeholder="Search APIs"
            />
          </div>
          <div className="shrink-0">
            <UIButton
              className="h-7"
              size="sm"
              leftIcon={<Plus />}
              onClick={handleCreateAction}
              disabled={isMember}
            >
              Create API
            </UIButton>
          </div>
        </div>
        <div className="min-h-0 flex-1 px-2 pt-2">
          <Table<APITableRow>
            data={paginatedRows}
            rowKey="id"
            columns={columns}
            loading={isLoading || !templates}
            onRowClick={handleActionClick}
            emptyContent={
              isNoActionsState ? (
                <NoActionsState />
              ) : (
                <div className="flex flex-col items-center justify-center gap-2 py-16">
                  <SearchX className="h-8 w-8 text-muted-foreground" />
                  <p className="text-sm font-medium">No results found</p>
                  <p className="text-xs text-muted-foreground">Try adjusting your search terms</p>
                </div>
              )
            }
            pagination={
              !isNoActionsState ? (
                <PaginationWrapper
                  currentPage={effectivePage}
                  totalPages={totalPages}
                  rowsPerPage={ROWS_PER_PAGE}
                  totalFiltered={tableRows.length}
                  onPageChange={(page) => {
                    setCurrentPage(Math.min(Math.max(1, page), totalPages));
                  }}
                  onRowsPerPageChange={() => {}}
                  entitySingular="API"
                  entityPlural="APIs"
                />
              ) : undefined
            }
          />
        </div>
      </div>

      <Dialog open={showCreateDialog} onOpenChange={setShowCreateDialog}>
        <DialogContent className="sm:max-w-[425px]">
          <DialogHeader>
            <DialogTitle>Create a new API</DialogTitle>
            <DialogDescription>Give your API a name and optional description.</DialogDescription>
          </DialogHeader>
          <div className="space-y-4 py-2">
            <div className="space-y-2">
              <label className="text-sm font-medium">Name</label>
              <Input
                value={createName}
                onChange={(e) => setCreateName(e.target.value)}
                placeholder="api_name"
                autoFocus
              />
            </div>
            <div className="space-y-2">
              <label className="text-sm font-medium">Description</label>
              <Textarea
                value={createDescription}
                onChange={(e) => setCreateDescription(e.target.value)}
                placeholder="What does this API do?"
                rows={3}
              />
            </div>
          </div>
          <DialogFooter>
            <Button
              variant="outline"
              size="sm"
              onClick={() => setShowCreateDialog(false)}
              disabled={isCreating}
            >
              Cancel
            </Button>
            <Button
              size="sm"
              onClick={handleConfirmCreate}
              disabled={!createName.trim() || isCreating}
            >
              {isCreating ? 'Creating...' : 'Create'}
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </div>
  );
};

export default withProtectedRoute(APIPage, AuthRole.MEMBER);
