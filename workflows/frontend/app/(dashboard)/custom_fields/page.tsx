'use client';

import { useState, useCallback, useMemo, useEffect } from 'react';
import {
  useGetAllCustomFields,
  useAddCustomField,
  useUpdateCustomField,
  useDeleteCustomField,
  useArchiveCustomField,
  useUnarchiveCustomField,
  useBackfillCustomField,
} from './page.state';
import { Button as UIButton } from '@/packages/ui/Button';
import {
  Plus,
  SearchX,
  MoreHorizontal,
  Pencil,
  Trash2,
  Archive,
  ArchiveRestore,
  Play,
} from 'lucide-react';
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuTrigger,
} from '@/components/ui/dropdown-menu';
import AnimatedEmptyState from '@/components/cards/emptyCards/animatedEmptyCards';
import CustomFieldsEmptyDisplayCards from '@/components/cards/emptyCards/animatedEmptyCards/customFieldsEmptyDisplay';
import { AuthRole } from '@/types/auth';
import { withProtectedRoute } from '@/hooks/auth/withProtectedRoute';
import { CustomField, CustomFieldScope, CUSTOM_FIELD_STATUS, isCustomFieldArchived } from './types';
import CustomFieldDialog from './components/dialogs/custom-field-dialog';
import DeleteCustomFieldDialog from './components/dialogs/delete-custom-field-dialog';
import BackfillCustomFieldDialog from './components/dialogs/backfill-custom-field-dialog';
import useIsMemberRole from '@/hooks/auth/useIsMemberRole';
import { useIsLeastRole } from '@/hooks/auth/useIsLeastRole';
import { useAgents } from '../agents/page.state';
import { useActiveTeamHeader } from '@/hooks/useTeams';
import { Table, type TableColumn } from '@/packages/ui/Table';
import { ToolbarSearch } from '../tickets/components/tickets-toolbar/ToolbarSearch';
import { TOOLBAR_ELEVATION_SHADOW } from '../tickets/components/tickets-toolbar/constants';
import ButtonIcon from '@/app/components/icons/nucleo/outline/button';
import { PaginationWrapper } from '@/components/ui/pagination';
import { ScopeIndicators } from './components/ScopeIndicators';
import { customFieldTypesList } from '@/lists/customFields/customFieldTypesList';
import { stringToSentenceCase } from '@/lib/strings/stringToSentenceCase';
import { TicketCellContent } from '../tickets/components/tickets-table/components/ticket-cell';
import React from 'react';

enum ModalType {
  NONE,
  CREATE,
  EDIT,
  DELETE,
  ARCHIVE,
  UNARCHIVE,
  BACKFILL,
}

enum View {
  FIELDS = 'fields',
  ARCHIVED = 'archived',
}

const VIEW_OPTIONS = [
  { label: 'All', value: View.FIELDS },
  { label: 'Archived', value: View.ARCHIVED },
];

type CustomFieldTableRow = {
  id: string;
  name: string;
  field_type: string;
  description: string;
  scopes: string;
  actions?: string;
};

const ROWS_PER_PAGE = 50;

const PageShell: React.FC<{ toolbar?: React.ReactNode; children: React.ReactNode }> = ({
  toolbar,
  children,
}) => (
  <div className="h-full min-h-0">
    <div className="flex h-full min-h-0 flex-col overflow-hidden bg-background">
      <div className="flex h-12 w-full items-center gap-2 border-b border-b-black/[0.09] p-2">
        <div className="flex h-7 shrink-0 items-center gap-1.5 overflow-hidden rounded-lg py-1.5 pl-1 pr-1.5">
          <div className="flex size-5 items-center justify-center rounded-md">
            <ButtonIcon className="size-3 text-[#202020]" width={12} height={12} />
          </div>
          <span className="whitespace-nowrap text-xs font-medium leading-4 text-[#202020]">
            Custom fields
          </span>
        </div>
        {toolbar}
      </div>
      {children}
    </div>
  </div>
);

const CustomFieldsPage: React.FC = () => {
  const isMember = useIsMemberRole();
  const [view, setView] = useState<View>(View.FIELDS);
  const { data: customFields, isLoading } = useGetAllCustomFields(
    view === View.ARCHIVED ? CUSTOM_FIELD_STATUS.ARCHIVED : CUSTOM_FIELD_STATUS.ACTIVE,
  ) as { data: CustomField[] | undefined; isLoading: boolean };
  const isOrgAdmin = useIsLeastRole(AuthRole.ADMIN);
  const { data: agentsData, isLoading: isAgentsLoading } = useAgents();
  const activeTeamId = useActiveTeamHeader();
  const addCustomField = useAddCustomField();
  const updateCustomField = useUpdateCustomField();
  const deleteCustomField = useDeleteCustomField();
  const archiveCustomField = useArchiveCustomField();
  const unarchiveCustomField = useUnarchiveCustomField();
  const backfillCustomField = useBackfillCustomField();
  const [searchQuery, setSearchQuery] = useState('');
  const [currentPage, setCurrentPage] = useState(1);
  const [selectedCustomField, setSelectedCustomField] = useState<CustomField | null>(null);
  const [activeModal, setActiveModal] = useState<ModalType>(ModalType.NONE);

  const handleAddClick = useCallback(() => {
    addCustomField.reset();
    setActiveModal(ModalType.CREATE);
  }, [addCustomField]);

  const handleCloseDialog = useCallback(() => {
    setActiveModal(ModalType.NONE);
    setSelectedCustomField(null);
  }, []);

  const handleSuccess = useCallback(() => {
    setActiveModal(ModalType.NONE);
    setSelectedCustomField(null);
  }, []);

  useEffect(() => {
    if (activeModal === ModalType.CREATE && addCustomField.isSuccess) {
      handleSuccess();
    }
  }, [activeModal, addCustomField.isSuccess, handleSuccess]);

  const handleArchive = useCallback(
    (customField: CustomField) => {
      if (customField.id) {
        archiveCustomField.mutate(customField.id, { onSuccess: handleSuccess });
      }
    },
    [archiveCustomField, handleSuccess],
  );

  const handleUnarchive = useCallback(
    (customField: CustomField) => {
      if (customField.id) {
        unarchiveCustomField.mutate(customField.id, { onSuccess: handleSuccess });
      }
    },
    [unarchiveCustomField, handleSuccess],
  );

  const handleBackfillClick = useCallback((customField: CustomField) => {
    setSelectedCustomField(customField);
    setActiveModal(ModalType.BACKFILL);
  }, []);

  const handleSearchChange = useCallback((value: string) => {
    setSearchQuery(value);
    setCurrentPage(1);
  }, []);

  const teamAgentTemplateIds = useMemo(() => {
    const ids = agentsData?.agent_templates?.map((template) => template.id) || [];
    return new Set(ids);
  }, [agentsData]);

  const filteredCustomFields = useMemo(() => {
    if (!customFields || !Array.isArray(customFields)) return [];
    let filtered = customFields;
    if (searchQuery) {
      filtered = filtered.filter(
        (cf) =>
          cf.id?.toLowerCase().includes(searchQuery.toLowerCase()) ||
          cf.name?.toLowerCase().includes(searchQuery.toLowerCase()) ||
          cf.description?.toLowerCase().includes(searchQuery.toLowerCase()),
      );
    }
    filtered = filtered.filter((cf) => cf.used_in_rubrics !== true);
    return filtered;
  }, [customFields, searchQuery]);

  const filteredAndAccessibleCustomFields = useMemo(() => {
    if (!filteredCustomFields?.length) return [];
    return filteredCustomFields
      .map((customField) => {
        const hasTeamAccess =
          !Array.isArray(customField.attachments) ||
          customField.attachments.some((att: any) => {
            if (att.scope === CustomFieldScope.TEAM) return att.team_id === activeTeamId;
            if (att.scope === CustomFieldScope.TEMPLATE)
              return teamAgentTemplateIds.has(att.agent_template_id);
            if (att.scope === CustomFieldScope.AGENT) return true;
            return false;
          });
        return hasTeamAccess ? customField : null;
      })
      .filter((cf): cf is NonNullable<typeof cf> => cf !== null);
  }, [filteredCustomFields, teamAgentTemplateIds, activeTeamId]);

  const fieldById = useMemo(() => {
    return filteredAndAccessibleCustomFields.reduce(
      (acc, cf, index) => {
        acc[cf.id || `__cf_${index}`] = cf;
        return acc;
      },
      {} as Record<string, CustomField>,
    );
  }, [filteredAndAccessibleCustomFields]);

  const tableRows = useMemo<CustomFieldTableRow[]>(() => {
    return filteredAndAccessibleCustomFields.map((cf, index) => {
      const rowId = cf.id || `__cf_${index}`;
      const typeLabel =
        customFieldTypesList.find((t) => t.value === cf.field_type)?.label ||
        stringToSentenceCase((cf.field_type as unknown as string) || '');
      return {
        id: rowId,
        name: cf.name || '',
        field_type: typeLabel,
        description: cf.description || '',
        scopes: rowId,
        ...(isMember ? {} : { actions: rowId }),
      };
    });
  }, [filteredAndAccessibleCustomFields, isMember]);

  const totalPages = useMemo(
    () => Math.max(1, Math.ceil(tableRows.length / ROWS_PER_PAGE)),
    [tableRows.length],
  );
  const paginatedRows = useMemo(() => {
    const start = (currentPage - 1) * ROWS_PER_PAGE;
    return tableRows.slice(start, start + ROWS_PER_PAGE);
  }, [currentPage, tableRows]);

  useEffect(() => {
    setCurrentPage(1);
  }, [view, searchQuery]);

  useEffect(() => {
    if (currentPage > totalPages) setCurrentPage(totalPages);
  }, [currentPage, totalPages]);

  const columns = useMemo<TableColumn<CustomFieldTableRow>[]>(() => {
    const base: TableColumn<CustomFieldTableRow>[] = [
      {
        dataKey: 'name',
        title: 'Name',
        width: '250px',
        render: (value, row) => (
          <TicketCellContent value={value} cellKey="name" copyable isPrimaryColumn fullData={row} />
        ),
      },
      {
        dataKey: 'field_type',
        title: 'Field type',
        width: '150px',
        render: (value) => (
          <span className="text-xs leading-4 text-secondary">{String(value || '—')}</span>
        ),
      },
      {
        dataKey: 'scopes',
        title: 'Active scopes',
        width: '250px',
        render: (_value, row) => {
          const cf = fieldById[row.id];
          if (!cf) return <span className="text-xs leading-4 text-placeholder">—</span>;
          return <ScopeIndicators attachments={cf.attachments} />;
        },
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
            <span className="text-xs leading-4 text-placeholder">—</span>
          );
        },
      },
    ];

    if (!isMember) {
      base.push({
        dataKey: 'actions',
        title: '',
        width: '80px',
        render: (_value, row) => {
          const cf = fieldById[row.id];
          if (!cf) return null;
          const isArchived = isCustomFieldArchived(cf);
          return (
            <div className="flex justify-end">
              <DropdownMenu>
                <DropdownMenuTrigger asChild>
                  <button
                    type="button"
                    className="inline-flex h-7 w-7 items-center justify-center rounded-md p-0 hover:bg-accent"
                    onClick={(e) => e.stopPropagation()}
                  >
                    <MoreHorizontal className="h-4 w-4 text-secondary" />
                    <span className="sr-only">Open menu</span>
                  </button>
                </DropdownMenuTrigger>
                <DropdownMenuContent align="end">
                  <DropdownMenuItem
                    onClick={(e) => {
                      e.stopPropagation();
                      setSelectedCustomField(cf);
                      setActiveModal(ModalType.EDIT);
                    }}
                  >
                    <Pencil className="mr-2 h-4 w-4" />
                    Edit
                  </DropdownMenuItem>
                  {!isArchived && (
                    <DropdownMenuItem
                      onClick={(e) => {
                        e.stopPropagation();
                        handleBackfillClick(cf);
                      }}
                    >
                      <Play className="mr-2 h-4 w-4" />
                      Backfill
                    </DropdownMenuItem>
                  )}
                  {!isArchived && (
                    <DropdownMenuItem
                      onClick={(e) => {
                        e.stopPropagation();
                        handleArchive(cf);
                      }}
                    >
                      <Archive className="mr-2 h-4 w-4" />
                      Archive
                    </DropdownMenuItem>
                  )}
                  {isArchived && (
                    <DropdownMenuItem
                      onClick={(e) => {
                        e.stopPropagation();
                        handleUnarchive(cf);
                      }}
                    >
                      <ArchiveRestore className="mr-2 h-4 w-4" />
                      Unarchive
                    </DropdownMenuItem>
                  )}
                  {isArchived && (
                    <DropdownMenuItem
                      className="text-red-600"
                      onClick={(e) => {
                        e.stopPropagation();
                        setSelectedCustomField(cf);
                        setActiveModal(ModalType.DELETE);
                      }}
                    >
                      <Trash2 className="mr-2 h-4 w-4" />
                      Delete
                    </DropdownMenuItem>
                  )}
                </DropdownMenuContent>
              </DropdownMenu>
            </div>
          );
        },
      });
    }
    return base;
  }, [isMember, fieldById, handleArchive, handleUnarchive, handleBackfillClick]);

  const dataReady = customFields !== undefined && !isAgentsLoading;
  const isNoCustomFieldsState =
    dataReady &&
    filteredCustomFields.length === 0 &&
    !searchQuery &&
    view === View.FIELDS &&
    customFields.length === 0;

  return (
    <PageShell
      toolbar={
        <>
          <ViewSwitcher view={view} onViewChange={setView} />
          <div className="min-w-0 flex-1">
            <ToolbarSearch
              value={searchQuery}
              onChange={handleSearchChange}
              placeholder="Search custom fields"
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
              Create custom field
            </UIButton>
          </div>
        </>
      }
    >
      <div className="min-h-0 flex-1 px-2 pt-2">
        <Table<CustomFieldTableRow>
          data={paginatedRows}
          rowKey="id"
          columns={columns}
          loading={isLoading || isAgentsLoading || !customFields}
          onRowClick={(row) => {
            const cf = fieldById[row.id];
            if (cf) {
              setSelectedCustomField(cf);
              setActiveModal(ModalType.EDIT);
            }
          }}
          emptyContent={
            isNoCustomFieldsState ? (
              <AnimatedEmptyState
                displayCards={<CustomFieldsEmptyDisplayCards />}
                title="No custom fields yet"
                description="Add your first custom field here to associate with your agents."
                actionButton={
                  <UIButton
                    size="sm"
                    leftIcon={<Plus />}
                    onClick={handleAddClick}
                    disabled={isMember}
                  >
                    Create custom field
                  </UIButton>
                }
              />
            ) : (
              <div className="flex flex-col items-center justify-center gap-2 py-16">
                <SearchX className="h-8 w-8 text-muted-foreground" />
                <p className="text-sm font-medium">No custom fields</p>
                <p className="text-xs text-muted-foreground">
                  {searchQuery
                    ? 'Try adjusting your search terms'
                    : view === View.ARCHIVED
                      ? 'No archived custom fields.'
                      : 'Create your first custom field to get started.'}
                </p>
              </div>
            )
          }
          pagination={
            !isNoCustomFieldsState ? (
              <PaginationWrapper
                currentPage={currentPage}
                totalPages={totalPages}
                rowsPerPage={ROWS_PER_PAGE}
                totalFiltered={tableRows.length}
                onPageChange={(page) => setCurrentPage(Math.min(Math.max(1, page), totalPages))}
                onRowsPerPageChange={() => {}}
                entitySingular="custom field"
                entityPlural="custom fields"
              />
            ) : undefined
          }
        />
      </div>

      <CustomFieldDialog
        key={selectedCustomField?.id || 'create'}
        isOpen={
          activeModal === ModalType.CREATE ||
          (activeModal === ModalType.EDIT && !!selectedCustomField)
        }
        onClose={handleCloseDialog}
        onSuccess={handleSuccess}
        initialCustomField={selectedCustomField || undefined}
        onSubmit={
          activeModal === ModalType.CREATE ? addCustomField.mutate : updateCustomField.mutate
        }
      />
      {selectedCustomField && activeModal === ModalType.DELETE && (
        <DeleteCustomFieldDialog
          isOpen={activeModal === ModalType.DELETE}
          onClose={() => {
            setActiveModal(ModalType.NONE);
            setSelectedCustomField(null);
          }}
          customField={selectedCustomField!}
          onSuccess={handleSuccess}
          onDelete={deleteCustomField.mutate}
        />
      )}
      {selectedCustomField && activeModal === ModalType.BACKFILL && (
        <BackfillCustomFieldDialog
          isOpen={activeModal === ModalType.BACKFILL}
          onClose={() => {
            setActiveModal(ModalType.NONE);
            setSelectedCustomField(null);
          }}
          customField={selectedCustomField!}
          onSubmit={(request) => {
            backfillCustomField.mutate(request, { onSuccess: handleSuccess });
          }}
          isPending={backfillCustomField.isPending}
        />
      )}
    </PageShell>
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

export default withProtectedRoute(CustomFieldsPage, AuthRole.MEMBER);
