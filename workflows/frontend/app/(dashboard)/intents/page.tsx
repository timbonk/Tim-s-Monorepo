'use client';

import { useState, useCallback, useMemo, useEffect } from 'react';
import { Skeleton } from '@/components/ui/skeleton';
import { useAgentTemplates } from './page.state';
import { Button as UIButton } from '@/packages/ui/Button';
import { useGetAllTags, useGetAllIntents } from './page.state';
import { Plus, SearchX } from 'lucide-react';
import { Table, type TableColumn } from '@/packages/ui/Table';
import { TicketCellContent } from '../tickets/components/tickets-table/components/ticket-cell';
import { ToolbarSearch } from '../tickets/components/tickets-toolbar/ToolbarSearch';
import { TOOLBAR_ELEVATION_SHADOW } from '../tickets/components/tickets-toolbar/constants';
import EditTagDialog from './components/dialogs/edit-tag-dialog';
import AnimatedEmptyState from '@/components/cards/emptyCards/animatedEmptyCards';
import { AuthRole } from '@/types/auth';
import { withProtectedRoute } from '@/hooks/auth/withProtectedRoute';
import { Tag, Intent } from './types';
import React from 'react';
import TagsEmptyDisplayCards from '@/components/cards/emptyCards/animatedEmptyCards/tagsEmptyDisplayCards';
import CreateTagDialog from './components/dialogs/create-tag-dialog';
import DeleteTagDialog from './components/dialogs/delete-tag-dialog';
import useIsMemberRole from '@/hooks/auth/useIsMemberRole';
import CreateIntentDialog from './components/dialogs/create-intent-dialog';
import EditIntentDialog from './components/dialogs/edit-intent-dialog';
import DeleteIntentDialog from './components/dialogs/delete-intent-dialog';
import { UNCATEGORIZED_INTENT_NAME } from './constants';
import AirplayIcon from '@/app/components/icons/nucleo/outline/airplay';
import { PaginationWrapper } from '@/components/ui/pagination';

enum View {
  INTENTS = 'intents',
  TAGS = 'tags',
}

const VIEW_OPTIONS = [
  { label: 'Intents', value: View.INTENTS },
  { label: 'Tags', value: View.TAGS },
];

type IntentTableRow = {
  id: string;
  name: string;
  description: string;
  agent_template: string | null;
  updated_at: number;
  actions?: string;
};

type TagTableRow = {
  id: string;
  name: string;
  description: string;
  intent: string;
  updated_at: number;
  actions?: string;
};

const ROWS_PER_PAGE = 50;

const IntentsPage: React.FC = () => {
  const [view, setView] = useState<View>(View.INTENTS);
  const [isAddingTag, setIsAddingTag] = useState(false);
  const [isAddingIntent, setIsAddingIntent] = useState(false);
  const { data: tags, isLoading: isLoadingTags } = useGetAllTags();
  const { data: intents, isLoading: isLoadingIntents } = useGetAllIntents();

  const { data: agentTemplatesResp } = useAgentTemplates();

  const agentTemplateMap = useMemo(() => {
    const map: Record<string, string> = {};
    agentTemplatesResp?.agent_templates?.forEach((tpl: any) => {
      if (tpl.id) map[tpl.id] = tpl.name;
    });
    return map;
  }, [agentTemplatesResp]);

  const isMember = useIsMemberRole();
  const [searchQuery, setSearchQuery] = useState('');
  const [currentPage, setCurrentPage] = useState(1);
  const [selectedTag, setSelectedTag] = useState<Tag | null>(null);
  const [selectedIntent, setSelectedIntent] = useState<Intent | null>(null);
  const [isDeleteDialogOpen, setIsDeleteDialogOpen] = useState(false);
  const [isEditDialogOpen, setIsEditDialogOpen] = useState(false);
  const [isDeleteIntentDialogOpen, setIsDeleteIntentDialogOpen] = useState(false);
  const [isEditIntentDialogOpen, setIsEditIntentDialogOpen] = useState(false);

  const handleAddClick = useCallback(() => {
    if (view === View.TAGS) {
      setIsAddingTag(true);
    } else {
      setIsAddingIntent(true);
    }
  }, [view]);

  const handleCloseDialog = useCallback(() => {
    setIsAddingTag(false);
    setIsAddingIntent(false);
  }, []);

  function handleSuccess() {
    setIsAddingTag(false);
    setIsAddingIntent(false);
  }

  const handleViewChange = useCallback((nextView: View) => {
    setView(nextView);
    setCurrentPage(1);
  }, []);

  const handleSearchChange = useCallback((value: string) => {
    setSearchQuery(value);
    setCurrentPage(1);
  }, []);

  const intentMap = useMemo(() => {
    if (!intents) return {};
    return intents.reduce(
      (acc, intent) => {
        if (intent.id) acc[intent.id] = intent;
        return acc;
      },
      {} as Record<string, Intent>,
    );
  }, [intents]);

  const filteredTags = useMemo(() => {
    if (!tags || !Array.isArray(tags)) return [];
    if (!searchQuery) return tags;
    return tags.filter((tag) => {
      const intent = intentMap[tag.intent_id || ''];
      const intentName = intent?.name || '';
      return (
        tag.id?.toLowerCase().includes(searchQuery.toLowerCase()) ||
        tag.name?.toLowerCase().includes(searchQuery.toLowerCase()) ||
        tag.description?.toLowerCase().includes(searchQuery.toLowerCase()) ||
        intentName?.toLowerCase().includes(searchQuery.toLowerCase())
      );
    });
  }, [tags, searchQuery, intentMap]);

  const filteredIntents = useMemo(() => {
    if (!intents || !Array.isArray(intents)) return [];
    if (!searchQuery) return intents;
    return intents.filter((intent) => {
      return (
        intent.id?.toLowerCase().includes(searchQuery.toLowerCase()) ||
        intent.name?.toLowerCase().includes(searchQuery.toLowerCase()) ||
        intent.description?.toLowerCase().includes(searchQuery.toLowerCase())
      );
    });
  }, [intents, searchQuery]);

  // --- Intent table rows & columns ---

  const intentTableRows = useMemo<IntentTableRow[]>(() => {
    return filteredIntents
      .filter((intent): intent is Intent & { id: string } => !!intent.id)
      .map((intent) => ({
        id: intent.id,
        name: intent.name || '',
        description: intent.description || '',
        agent_template:
          intent.agent_template_id === null || intent.agent_template_id === undefined
            ? 'Global'
            : agentTemplatesResp
              ? (agentTemplateMap[intent.agent_template_id] ?? '')
              : null,
        updated_at: intent.updated_at ?? 0,
        ...(isMember ? {} : { actions: intent.id }),
      }));
  }, [filteredIntents, isMember, agentTemplateMap, agentTemplatesResp]);

  const intentColumns = useMemo<TableColumn<IntentTableRow>[]>(() => {
    const base: TableColumn<IntentTableRow>[] = [
      {
        dataKey: 'name',
        title: 'Name',
        width: '250px',
        render: (value, row) => (
          <TicketCellContent value={value} cellKey="name" copyable isPrimaryColumn fullData={row} />
        ),
      },
      {
        dataKey: 'description',
        title: 'Description',
        width: '350px',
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
        dataKey: 'agent_template',
        title: 'Agent template',
        width: '200px',
        render: (value) => {
          if (typeof value === 'string') {
            return <span className="text-xs leading-4 text-primary">{value || '-'}</span>;
          }
          return <Skeleton className="h-4 w-20 bg-skeleton animate-pulse rounded" />;
        },
      },
      {
        dataKey: 'updated_at',
        title: 'Last updated',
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
        render: (_value, row) => {
          const intent = intentMap[row.id];
          const isUncategorized = intent?.name === UNCATEGORIZED_INTENT_NAME;
          const actions: Record<string, unknown> = {
            onEdit: (e: React.MouseEvent) => {
              e.stopPropagation();
              if (!isUncategorized && intent) {
                setSelectedIntent(intent);
                setIsEditIntentDialogOpen(true);
              }
            },
            editText: 'Edit',
            isEditDisabled: isUncategorized,
          };
          if (!isUncategorized) {
            actions.onDelete = (e: React.MouseEvent) => {
              e.stopPropagation();
              if (intent) {
                setSelectedIntent(intent);
                setIsDeleteIntentDialogOpen(true);
              }
            };
            actions.deleteText = 'Delete';
          }
          return <TicketCellContent value={actions} cellKey="actions" fullData={row} />;
        },
      });
    }
    return base;
  }, [isMember, intentMap]);

  // --- Tag table rows & columns ---

  const tagTableRows = useMemo<TagTableRow[]>(() => {
    return filteredTags
      .filter((tag): tag is Tag & { id: string } => !!tag.id)
      .map((tag) => {
        const intent = intentMap[tag.intent_id || ''];
        return {
          id: tag.id,
          name: tag.name || '',
          description: tag.description || '',
          intent: intent?.name || '',
          updated_at: tag.updated_at ?? 0,
          ...(isMember ? {} : { actions: tag.id }),
        };
      });
  }, [filteredTags, isMember, intentMap]);

  const tagColumns = useMemo<TableColumn<TagTableRow>[]>(() => {
    const base: TableColumn<TagTableRow>[] = [
      {
        dataKey: 'name',
        title: 'Name',
        width: '250px',
        render: (value, row) => (
          <TicketCellContent value={value} cellKey="name" copyable isPrimaryColumn fullData={row} />
        ),
      },
      {
        dataKey: 'description',
        title: 'Description',
        width: '350px',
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
        dataKey: 'intent',
        title: 'Intent',
        width: '150px',
        render: (value) => (
          <span className="text-xs leading-4 text-primary">{String(value || '-')}</span>
        ),
      },
      {
        dataKey: 'updated_at',
        title: 'Last updated',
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
        render: (_value, row) => {
          const tag = filteredTags.find((t) => t.id === row.id);
          return (
            <TicketCellContent
              value={{
                onEdit: (e: React.MouseEvent) => {
                  e.stopPropagation();
                  if (tag) {
                    setSelectedTag(tag);
                    setIsEditDialogOpen(true);
                  }
                },
                onDelete: (e: React.MouseEvent) => {
                  e.stopPropagation();
                  if (tag) {
                    setSelectedTag(tag);
                    setIsDeleteDialogOpen(true);
                  }
                },
                editText: 'Edit',
                deleteText: 'Delete',
              }}
              cellKey="actions"
              fullData={row}
            />
          );
        },
      });
    }
    return base;
  }, [isMember, filteredTags]);

  // --- Pagination ---

  const activeRows = view === View.INTENTS ? intentTableRows : tagTableRows;
  const totalPages = useMemo(
    () => Math.max(1, Math.ceil(activeRows.length / ROWS_PER_PAGE)),
    [activeRows.length],
  );
  const paginatedRows = useMemo(() => {
    const start = (currentPage - 1) * ROWS_PER_PAGE;
    return activeRows.slice(start, start + ROWS_PER_PAGE);
  }, [currentPage, activeRows]);

  useEffect(() => {
    if (currentPage > totalPages) setCurrentPage(totalPages);
  }, [currentPage, totalPages]);

  const currentIntents = intents || [];

  function NoDataState({ onAddClick }: { onAddClick: () => void }) {
    return (
      <AnimatedEmptyState
        displayCards={<TagsEmptyDisplayCards />}
        title={`No ${view} yet`}
        description={`Add your first ${view.slice(0, -1)} to start automatically categorizing your tickets`}
        actionButton={
          <UIButton size="sm" leftIcon={<Plus />} onClick={onAddClick} disabled={isMember}>
            Create {view.slice(0, -1)}
          </UIButton>
        }
      />
    );
  }

  const isNoDataState =
    (view === View.TAGS && tags?.length === 0) || (view === View.INTENTS && intents?.length === 0);

  const isLoading = view === View.INTENTS ? isLoadingIntents : isLoadingTags;

  return (
    <div className="h-full min-h-0">
      <div className="flex h-full min-h-0 flex-col overflow-hidden bg-background">
        <div className="flex h-12 w-full items-center gap-2 border-b border-b-black/[0.09] p-2">
          <div className="flex h-7 shrink-0 items-center gap-1.5 overflow-hidden rounded-lg py-1.5 pl-1 pr-1.5">
            <div className="flex size-5 items-center justify-center rounded-md">
              <AirplayIcon className="size-3 text-[#202020]" width={12} height={12} />
            </div>
            <span className="whitespace-nowrap text-xs font-medium leading-4 text-[#202020]">
              Intents
            </span>
          </div>

          <ViewSwitcher view={view} onViewChange={handleViewChange} />

          <div className="min-w-0 flex-1">
            <ToolbarSearch
              value={searchQuery}
              onChange={handleSearchChange}
              placeholder={`Search ${view}`}
            />
          </div>
          <div className="shrink-0">
            <UIButton
              className="h-7"
              size="sm"
              leftIcon={<Plus />}
              onClick={handleAddClick}
              disabled={isMember}
            >
              Create {view === View.TAGS ? 'tag' : 'intent'}
            </UIButton>
          </div>
        </div>
        <div className="min-h-0 flex-1 px-2 pt-2">
          {view === View.INTENTS ? (
            <Table<IntentTableRow>
              data={paginatedRows as IntentTableRow[]}
              rowKey="id"
              columns={intentColumns}
              loading={isLoading}
              onRowClick={(row) => {
                const intent = intentMap[row.id];
                if (intent) {
                  setSelectedIntent(intent);
                  setIsEditIntentDialogOpen(true);
                }
              }}
              emptyContent={
                isNoDataState ? (
                  <NoDataState onAddClick={handleAddClick} />
                ) : (
                  <div className="flex flex-col items-center justify-center gap-2 py-16">
                    <SearchX className="h-8 w-8 text-muted-foreground" />
                    <p className="text-sm font-medium">No results found</p>
                    <p className="text-xs text-muted-foreground">Try adjusting your search terms</p>
                  </div>
                )
              }
              pagination={
                !isNoDataState ? (
                  <PaginationWrapper
                    currentPage={currentPage}
                    totalPages={totalPages}
                    rowsPerPage={ROWS_PER_PAGE}
                    totalFiltered={activeRows.length}
                    onPageChange={(page) => setCurrentPage(Math.min(Math.max(1, page), totalPages))}
                    onRowsPerPageChange={() => {}}
                    entitySingular="intent"
                    entityPlural="intents"
                  />
                ) : undefined
              }
            />
          ) : (
            <Table<TagTableRow>
              data={paginatedRows as TagTableRow[]}
              rowKey="id"
              columns={tagColumns}
              loading={isLoading}
              onRowClick={(row) => {
                const tag = filteredTags.find((t) => t.id === row.id);
                if (tag) {
                  setSelectedTag(tag);
                  setIsEditDialogOpen(true);
                }
              }}
              emptyContent={
                isNoDataState ? (
                  <NoDataState onAddClick={handleAddClick} />
                ) : (
                  <div className="flex flex-col items-center justify-center gap-2 py-16">
                    <SearchX className="h-8 w-8 text-muted-foreground" />
                    <p className="text-sm font-medium">No results found</p>
                    <p className="text-xs text-muted-foreground">Try adjusting your search terms</p>
                  </div>
                )
              }
              pagination={
                !isNoDataState ? (
                  <PaginationWrapper
                    currentPage={currentPage}
                    totalPages={totalPages}
                    rowsPerPage={ROWS_PER_PAGE}
                    totalFiltered={activeRows.length}
                    onPageChange={(page) => setCurrentPage(Math.min(Math.max(1, page), totalPages))}
                    onRowsPerPageChange={() => {}}
                    entitySingular="tag"
                    entityPlural="tags"
                  />
                ) : undefined
              }
            />
          )}
        </div>
      </div>

      {isAddingTag && (
        <CreateTagDialog
          isOpen={isAddingTag}
          onClose={handleCloseDialog}
          onSuccess={handleSuccess}
          existingTags={tags || []}
        />
      )}

      {isAddingIntent && (
        <CreateIntentDialog
          isOpen={isAddingIntent}
          onClose={handleCloseDialog}
          onSuccess={handleSuccess}
          existingIntents={currentIntents}
        />
      )}

      {selectedTag?.id && (
        <>
          <DeleteTagDialog
            isOpen={isDeleteDialogOpen}
            onClose={() => {
              setIsDeleteDialogOpen(false);
              setSelectedTag(null);
            }}
            tag={{
              id: selectedTag.id,
              name: selectedTag.name || '',
              description: selectedTag.description || '',
            }}
          />
          <EditTagDialog
            isOpen={isEditDialogOpen}
            onClose={() => {
              setIsEditDialogOpen(false);
              setSelectedTag(null);
            }}
            tag={selectedTag}
            existingTags={tags || []}
          />
        </>
      )}

      {selectedIntent?.id && (
        <>
          <DeleteIntentDialog
            isOpen={isDeleteIntentDialogOpen}
            onClose={() => {
              setIsDeleteIntentDialogOpen(false);
              setSelectedIntent(null);
            }}
            intent={{
              id: selectedIntent.id,
              name: selectedIntent.name || '',
              description: selectedIntent.description || '',
            }}
          />
          <EditIntentDialog
            isOpen={isEditIntentDialogOpen}
            onClose={() => {
              setIsEditIntentDialogOpen(false);
              setSelectedIntent(null);
            }}
            intent={selectedIntent}
            existingIntents={currentIntents}
          />
        </>
      )}
    </div>
  );
};

const ViewSwitcher = React.memo(function ViewSwitcher({
  view,
  onViewChange,
}: {
  view: View;
  onViewChange: (view: View) => void;
}) {
  return (
    <div className="flex items-center gap-0.5 h-8 p-1 rounded-[10px] bg-black/[0.06] backdrop-blur-[6px] shrink-0">
      {VIEW_OPTIONS.map((option) => {
        const isActive = option.value === view;
        return (
          <button
            key={option.value}
            type="button"
            onClick={() => onViewChange(option.value)}
            className={`flex items-center justify-center rounded-md shrink-0 text-xs text-center leading-6 h-6 px-2 transition-colors ${
              isActive
                ? 'font-medium text-[#202020] bg-[#fcfcfc]'
                : 'font-normal text-[#646464] hover:text-[#202020]'
            }`}
            style={isActive ? { boxShadow: TOOLBAR_ELEVATION_SHADOW } : undefined}
          >
            <span className="relative whitespace-nowrap">
              <span className="invisible font-medium">{option.label}</span>
              <span className="absolute inset-0 flex items-center justify-center">
                {option.label}
              </span>
            </span>
          </button>
        );
      })}
    </div>
  );
});

export default withProtectedRoute(IntentsPage, AuthRole.MEMBER);
