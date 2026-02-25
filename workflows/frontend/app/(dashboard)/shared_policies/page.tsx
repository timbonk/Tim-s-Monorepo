'use client';

import { useState, useMemo, useRef, useEffect, useCallback } from 'react';
import { useSearchParams, useRouter } from 'next/navigation';
import {
  useListTemplates,
  useCreateTemplate,
  usePublishTemplate,
  useGetVersions,
  useUpdateTemplate,
  useDeleteTemplate,
} from './page.state';
import {
  SHARED_POLICY_TYPES,
  SharedPolicyType,
  SharedPolicyTemplate,
  SharedPolicyVersion,
  BlockNotePayload,
  SharedPolicyDialogStep,
  VersionViewType,
} from './types';
import { useTeams } from '@/hooks/useTeams';
import { Button } from '@/components/ui/button';
import { Button as UIButton } from '@/packages/ui/Button';
import { Input } from '@/components/ui/input';
import { Textarea } from '@/components/ui/textarea';
import { Label } from '@/components/ui/label';
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from '@/components/ui/select';
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from '@/components/ui/dialog';
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuTrigger,
} from '@/components/ui/dropdown-menu';
import { Tooltip, TooltipContent, TooltipProvider, TooltipTrigger } from '@/components/ui/tooltip';
// No tabbed UI for this dialog; open create or attach in focused mode
import { MarkdownEditor } from '@/components/Markdown/DynamicEditor';
import { useActiveTeamHeader } from '@/hooks/useTeams';
import { formatDate } from '@/app/(dashboard)/knowledge/utils';
import type { SessionTeamInfo } from '@/types/teams';
import { Table, type TableColumn } from '@/packages/ui/Table';
import Page2Icon from '@/app/components/icons/nucleo/outline/page-2';
import DotsIcon from '@/app/components/icons/nucleo/outline/dots';
import { ToolbarSearch } from '@/app/(dashboard)/tickets/components/tickets-toolbar/ToolbarSearch';
import { normalizeSearchQuery, filterByTextFields } from '@/app/(dashboard)/utils';
import { Edit, Plus, SearchX, Trash2, UploadCloud } from 'lucide-react';
import { SharedPolicySidebar } from '@/app/(dashboard)/shared_policies/components/SharedPolicySidebar';
import { AttachAgentDialog } from '@/app/(dashboard)/shared_policies/components/AttachAgentDialog';
import { toast } from 'sonner';
import { SHARED_POLICY_POLLING } from './constants';
import { useAtomValue } from 'jotai';
import { isAtlasSidebarOpenAtom, atlasSidebarWidthAtom } from '@/jotai/dashboard';
import { WithIcon } from '@/components/typography/brand';
import { PaginationWrapper } from '@/components/ui/pagination';

type SharedPolicyTableRow = {
  id: string;
  name: string;
  description: string;
  attachments_count: number;
  isSelected: boolean;
  actions: string;
};

const SharedPoliciesPage = () => {
  const ROWS_PER_PAGE = 50;
  const router = useRouter();
  const searchParams = useSearchParams();
  const { data, isLoading, refetch } = useListTemplates();
  const createTemplate = useCreateTemplate();
  const publishTemplate = usePublishTemplate();
  const updateTemplate = useUpdateTemplate();
  const deleteTemplate = useDeleteTemplate();
  const [showDialog, setShowDialog] = useState(false);
  const [editingTemplate, setEditingTemplate] = useState<SharedPolicyTemplate | null>(null);
  const [dialogStep, setDialogStep] = useState<SharedPolicyDialogStep>(
    SharedPolicyDialogStep.METADATA,
  );
  const [selectedVersionView, setSelectedVersionView] = useState<VersionViewType | string>(
    VersionViewType.DRAFT,
  );

  // Sidebar selection state synced with URL
  const [selectedTemplateId, setSelectedTemplateId] = useState<string | null>(null);

  // Delete confirmation dialog state
  const [templateToDelete, setTemplateToDelete] = useState<SharedPolicyTemplate | null>(null);
  const [showDeleteDialog, setShowDeleteDialog] = useState(false);

  // Attach agent dialog state
  const [showAttachDialog, setShowAttachDialog] = useState(false);
  const [attachTemplateId, setAttachTemplateId] = useState<string | null>(null);
  const [currentPage, setCurrentPage] = useState(1);

  // Atlas sidebar state (for layout coordination)
  const isAtlasSidebarOpen = useAtomValue(isAtlasSidebarOpenAtom);
  const atlasSidebarWidth = useAtomValue(atlasSidebarWidthAtom);

  // Create form state
  const activeTeamId = useActiveTeamHeader();
  const { currentTeam, availableTeams } = useTeams();
  const [name, setName] = useState('');
  const myTeams = (availableTeams || []) as SessionTeamInfo['available_teams'];
  const [description, setDescription] = useState('');
  const [policyType, setPolicyType] = useState<SharedPolicyType | null>(null);
  const [runtimeConditionExpr, setRuntimeConditionExpr] = useState('');
  // Local editor state to avoid reinit flicker
  const [localBlocks, setLocalBlocks] = useState<BlockNotePayload['blocks']>([]);
  // Keep live edits in a ref so we don't feed value back every keystroke
  const editorBlocksRef = useRef<BlockNotePayload['blocks']>([]);
  // Track mount state to prevent state updates after unmount (for polling)
  const mountedRef = useRef<boolean>(true);
  // Track timeouts for cleanup
  const timeoutIdsRef = useRef<Set<NodeJS.Timeout>>(new Set());

  useEffect(() => {
    mountedRef.current = true;
    return () => {
      mountedRef.current = false;
      // Clean up any pending timeouts
      timeoutIdsRef.current.forEach((id) => clearTimeout(id));
      timeoutIdsRef.current.clear();
    };
  }, []);

  // Sync selectedTemplateId with URL params
  useEffect(() => {
    const templateIdFromUrl = searchParams.get('selected');
    if (templateIdFromUrl && templateIdFromUrl !== selectedTemplateId) {
      setSelectedTemplateId(templateIdFromUrl);
    } else if (!templateIdFromUrl && selectedTemplateId) {
      // URL param was removed but state still has selection - clear it
      setSelectedTemplateId(null);
    }
  }, [searchParams, selectedTemplateId]);

  const [searchQuery, setSearchQuery] = useState('');
  const templates = useMemo<SharedPolicyTemplate[]>(() => {
    // Safely validate templates data is an array
    if (!Array.isArray(data)) return [];
    return data as SharedPolicyTemplate[];
  }, [data]);
  const filteredTemplates = useMemo<SharedPolicyTemplate[]>(() => {
    return filterByTextFields(templates, normalizeSearchQuery(searchQuery), [
      'name',
      'description',
    ]);
  }, [templates, searchQuery]);

  // Keyboard navigation across SOPs when sidebar is open
  useEffect(() => {
    const onKeyDown = (e: KeyboardEvent) => {
      // Only when a template is selected (sidebar open)
      if (!selectedTemplateId) return;
      if (
        !(
          e.key === 'ArrowDown' ||
          e.key === 'ArrowUp' ||
          e.key === 'ArrowRight' ||
          e.key === 'ArrowLeft'
        )
      )
        return;

      // Skip arrow key handling when focus is in a form field
      const activeElement = document.activeElement;
      if (activeElement) {
        const tagName = activeElement.tagName.toLowerCase();
        const isFormField = tagName === 'input' || tagName === 'textarea' || tagName === 'select';
        const isContentEditable = activeElement.getAttribute('contenteditable') === 'true';
        if (isFormField || isContentEditable) return;
      }

      const list = filteredTemplates;
      if ((list?.length ?? 0) === 0) return;
      const idx = list.findIndex((t) => t.id === selectedTemplateId);
      if (idx < 0) return;
      e.preventDefault();
      e.stopPropagation();
      let nextIdx = idx;
      if (e.key === 'ArrowDown' || e.key === 'ArrowRight') {
        nextIdx = Math.min(idx + 1, list.length - 1);
      } else if (e.key === 'ArrowUp' || e.key === 'ArrowLeft') {
        nextIdx = Math.max(idx - 1, 0);
      }
      if (nextIdx !== idx) {
        const nextId = list[nextIdx]?.id;
        if (nextId) {
          setSelectedTemplateId(nextId);
          const p = new URLSearchParams(searchParams.toString());
          p.set('selected', nextId);
          router.replace(`?${p.toString()}`, { scroll: false });
        }
      }
    };
    window.addEventListener('keydown', onKeyDown);
    return () => {
      window.removeEventListener('keydown', onKeyDown);
    };
  }, [filteredTemplates, selectedTemplateId, router, searchParams]);

  const onCreate = async () => {
    if (!policyType) return; // must choose a type
    // Let backend seed DEFAULT_SCENARIO; do not send blocks here
    const created = await createTemplate.mutateAsync({
      name,
      description,
      team_id: activeTeamId || null,
      policy_type: policyType,
      runtime_condition_expr: runtimeConditionExpr,
    });
    // Keep dialog open and enter edit mode with server-seeded blocks
    setEditingTemplate(created);
    const seededBlocks = created?.blocks_draft?.blocks || [];
    setLocalBlocks(seededBlocks);
    editorBlocksRef.current = seededBlocks;
    // Refresh list to include the new row
    refetch();
  };

  // Versions for the currently edited template (for hasChanges/publish)
  const { data: editVersions, refetch: refetchVersions } = useGetVersions(
    editingTemplate?.id ?? null,
  );
  const [isComputingVersion, setIsComputingVersion] = useState<string | null>(null);
  const versions: SharedPolicyVersion[] = useMemo(() => {
    // Safely validate editVersions is an array
    if (!Array.isArray(editVersions)) return [];
    return editVersions as SharedPolicyVersion[];
  }, [editVersions]);
  const selectedVersion = useMemo<SharedPolicyVersion | null>(() => {
    if (selectedVersionView === VersionViewType.DRAFT) return null;
    return versions.find((v) => v.id === selectedVersionView) || null;
  }, [versions, selectedVersionView]);

  // Poll for computed metadata after publish
  const pollVersionComputed = useCallback(
    async (versionId: string) => {
      if (!mountedRef.current) return;
      setIsComputingVersion(versionId);

      for (let i = 0; i < SHARED_POLICY_POLLING.MAX_ATTEMPTS && mountedRef.current; i++) {
        // Create timeout and track it for cleanup
        const timeoutPromise = new Promise<void>((resolve) => {
          const timeoutId = setTimeout(() => {
            timeoutIdsRef.current.delete(timeoutId);
            resolve();
          }, SHARED_POLICY_POLLING.INTERVAL_MS);
          timeoutIdsRef.current.add(timeoutId);
        });

        await timeoutPromise;
        if (!mountedRef.current) break;

        const { data: freshVersions } = await refetchVersions();
        if (!mountedRef.current) break;

        // Safely validate versions
        const versionsArray = Array.isArray(freshVersions)
          ? (freshVersions as SharedPolicyVersion[])
          : [];
        const version = versionsArray.find((v) => v.id === versionId);
        if (version?.computed && Object.keys(version.computed).length > 0) {
          if (mountedRef.current) setIsComputingVersion(null);
          return;
        }
      }
      if (mountedRef.current) setIsComputingVersion(null);
    },
    [refetchVersions],
  );

  // Handlers extracted out of JSX for clarity/reuse
  const openEditTemplate = useCallback((tpl: SharedPolicyTemplate) => {
    setEditingTemplate(tpl);
    setName(tpl.name || '');
    setDescription(tpl.description || '');
    setPolicyType(tpl.policy_type as SharedPolicyType);
    setRuntimeConditionExpr(tpl.draft_runtime_condition_expr || '');
    setLocalBlocks(tpl?.blocks_draft?.blocks || []);
    editorBlocksRef.current = tpl?.blocks_draft?.blocks || [];
    setDialogStep(SharedPolicyDialogStep.METADATA);
    setSelectedVersionView(VersionViewType.DRAFT);
    setShowDialog(true);
  }, []);

  const startCreateTemplateFlow = useCallback(() => {
    setEditingTemplate(null);
    setName('');
    setDescription('');
    setPolicyType(null);
    setRuntimeConditionExpr('');
    setLocalBlocks([]);
    setDialogStep(SharedPolicyDialogStep.METADATA);
    setSelectedVersionView(VersionViewType.DRAFT);
    setShowDialog(true);
  }, []);

  const handleDialogOpenChange = useCallback((open: boolean) => {
    setShowDialog(open);
    if (!open) {
      setDialogStep(SharedPolicyDialogStep.METADATA);
      setSelectedVersionView(VersionViewType.DRAFT);
    }
  }, []);

  const handleContinueFromMetadata = useCallback(async () => {
    if (editingTemplate) {
      setDialogStep(SharedPolicyDialogStep.CONTENT);
      return;
    }
    await onCreate();
    setDialogStep(SharedPolicyDialogStep.CONTENT);
  }, [editingTemplate, onCreate]);

  const handleSaveDraft = useCallback(async () => {
    if (!editingTemplate) return;
    await updateTemplate.mutateAsync({
      templateId: editingTemplate.id,
      payload: {
        name,
        description,
        team_id: activeTeamId || null,
        policy_type: (policyType || editingTemplate.policy_type) as SharedPolicyType,
        blocks_draft: { name, blocks: editorBlocksRef.current ?? localBlocks },
        runtime_condition_expr: runtimeConditionExpr,
      },
    });
    setShowDialog(false);
    refetch();
  }, [
    editingTemplate,
    name,
    description,
    activeTeamId,
    policyType,
    runtimeConditionExpr,
    updateTemplate,
    localBlocks,
    refetch,
  ]);

  const handlePublish = useCallback(async () => {
    try {
      if (!editingTemplate) return;
      const updated = await updateTemplate.mutateAsync({
        templateId: editingTemplate.id,
        payload: {
          name,
          description,
          team_id: activeTeamId || null,
          policy_type: (policyType || editingTemplate.policy_type) as SharedPolicyType,
          blocks_draft: { name, blocks: editorBlocksRef.current ?? localBlocks },
          runtime_condition_expr: runtimeConditionExpr,
        },
      });
      const newVersion = await publishTemplate.mutateAsync(editingTemplate.id);
      if (newVersion?.id) {
        pollVersionComputed(newVersion.id);
      }
      await refetch();
      await refetchVersions();
      if (updated) {
        const freshBlocks = (updated.blocks_draft && updated.blocks_draft.blocks) || [];
        setEditingTemplate(updated);
        setName(updated.name || '');
        setDescription(updated.description || '');
        setPolicyType(updated.policy_type as SharedPolicyType);
        setLocalBlocks(freshBlocks);
        editorBlocksRef.current = freshBlocks;
      }
    } catch (error) {
      const message =
        error instanceof Error ? error.message : 'Failed to update or publish template';
      toast.error(message);
    }
  }, [
    editingTemplate,
    name,
    description,
    activeTeamId,
    policyType,
    runtimeConditionExpr,
    updateTemplate,
    publishTemplate,
    localBlocks,
    refetch,
    refetchVersions,
    pollVersionComputed,
  ]);

  // Sidebar handlers
  const handleCloseSidebar = useCallback(() => {
    setSelectedTemplateId(null);
    const params = new URLSearchParams(searchParams.toString());
    params.delete('selected');
    const newUrl = params.toString() ? `/shared_policies?${params.toString()}` : '/shared_policies';
    router.replace(newUrl, { scroll: false });
  }, [searchParams, router]);

  const handleRowClick = useCallback(
    (tpl: SharedPolicyTemplate) => {
      // Toggle behavior - clicking same row closes sidebar
      if (selectedTemplateId === tpl.id) {
        handleCloseSidebar();
        return;
      }

      setSelectedTemplateId(tpl.id);
      const params = new URLSearchParams(searchParams.toString());
      params.set('selected', tpl.id);
      router.replace(`/shared_policies?${params.toString()}`, { scroll: false });
    },
    [searchParams, router, selectedTemplateId, handleCloseSidebar],
  );

  // Get selected template for sidebar
  const selectedTemplate = useMemo(() => {
    return templates.find((t) => t.id === selectedTemplateId) || null;
  }, [templates, selectedTemplateId]);
  const templateById = useMemo(() => {
    return templates.reduce(
      (acc, template) => {
        acc[template.id] = template;
        return acc;
      },
      {} as Record<string, SharedPolicyTemplate>,
    );
  }, [templates]);

  // Get template for attach dialog and its versions
  const attachTemplate = useMemo(() => {
    return templates.find((t) => t.id === attachTemplateId) || null;
  }, [templates, attachTemplateId]);

  const { data: attachVersionsData } = useGetVersions(attachTemplateId);
  const attachVersions = (attachVersionsData || []) as SharedPolicyVersion[];

  // Handler for opening attach dialog
  const handleOpenAttachDialog = useCallback((templateId: string) => {
    setAttachTemplateId(templateId);
    setShowAttachDialog(true);
  }, []);

  // Policy sidebar width constant
  const POLICY_SIDEBAR_WIDTH = 420;

  const tableRows = useMemo<SharedPolicyTableRow[]>(() => {
    return filteredTemplates.map((tpl: SharedPolicyTemplate) => ({
      id: tpl.id,
      name: tpl.name,
      description: tpl.description || '',
      attachments_count: tpl.attachments_count || 0,
      isSelected: tpl.id === selectedTemplateId,
      actions: tpl.id,
    }));
  }, [filteredTemplates, selectedTemplateId]);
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
  }, [searchQuery]);

  useEffect(() => {
    if (currentPage > totalPages) {
      setCurrentPage(totalPages);
    }
  }, [currentPage, totalPages]);

  useEffect(() => {
    if (!selectedTemplateId) return;
    const idx = filteredTemplates.findIndex((t) => t.id === selectedTemplateId);
    if (idx < 0) return;
    const targetPage = Math.floor(idx / ROWS_PER_PAGE) + 1;
    setCurrentPage(targetPage);
  }, [selectedTemplateId, filteredTemplates]);

  const tableColumns = useMemo<TableColumn<SharedPolicyTableRow>[]>(() => {
    return [
      {
        dataKey: 'name',
        title: 'Name',
        width: selectedTemplate ? '200px' : '240px',
        render: (value, row) => (
          <div className="flex items-center gap-1.5">
            {row.isSelected && <span className="h-1.5 w-1.5 shrink-0 rounded-full bg-blue-500" />}
            <span className="truncate text-xs font-medium leading-4 text-primary">
              {String(value)}
            </span>
          </div>
        ),
      },
      {
        dataKey: 'description',
        title: 'Description',
        width: selectedTemplate ? '420px' : '560px',
        render: (value) => {
          const description = String(value || '');
          return description ? (
            <span className="truncate text-xs leading-4 text-secondary">{description}</span>
          ) : (
            <span className="italic text-xs leading-4 text-placeholder">No description</span>
          );
        },
      },
      {
        dataKey: 'actions',
        title: '',
        width: '80px',
        render: (_value, row) => {
          const template = templateById[row.id];
          const attachments = row.attachments_count || 0;
          const disableDelete = attachments > 0;
          return (
            <div
              className="flex justify-end"
              onClick={(event) => event.stopPropagation()}
              onMouseDown={(event) => event.stopPropagation()}
            >
              <DropdownMenu>
                <DropdownMenuTrigger asChild>
                  <Button
                    variant="ghost"
                    size="icon"
                    className="h-7 w-7 p-0"
                    onClick={(event) => event.stopPropagation()}
                    onMouseDown={(event) => event.stopPropagation()}
                  >
                    <DotsIcon
                      width={12}
                      height={12}
                      stroke="currentColor"
                      fill="currentColor"
                      className="text-secondary"
                    />
                    <span className="sr-only">Open menu</span>
                  </Button>
                </DropdownMenuTrigger>
                <DropdownMenuContent
                  align="end"
                  onClick={(event) => event.stopPropagation()}
                  onMouseDown={(event) => event.stopPropagation()}
                >
                  <DropdownMenuItem
                    onSelect={(event) => {
                      event.preventDefault();
                      event.stopPropagation();
                      if (template) openEditTemplate(template);
                    }}
                  >
                    <WithIcon icon={<Edit />}>Edit</WithIcon>
                  </DropdownMenuItem>
                  {disableDelete ? (
                    <TooltipProvider>
                      <Tooltip>
                        <TooltipTrigger asChild>
                          <div>
                            <DropdownMenuItem className="text-red-600 opacity-50" disabled>
                              <WithIcon icon={<Trash2 />}>Delete</WithIcon>
                            </DropdownMenuItem>
                          </div>
                        </TooltipTrigger>
                        <TooltipContent className="border">
                          Detach from {attachments} agent
                          {attachments > 1 ? 's' : ''} first
                        </TooltipContent>
                      </Tooltip>
                    </TooltipProvider>
                  ) : (
                    <DropdownMenuItem
                      className="text-red-600"
                      onSelect={(event) => {
                        event.preventDefault();
                        event.stopPropagation();
                        if (template) {
                          setTemplateToDelete(template);
                          setShowDeleteDialog(true);
                        }
                      }}
                    >
                      <WithIcon icon={<Trash2 />}>Delete</WithIcon>
                    </DropdownMenuItem>
                  )}
                </DropdownMenuContent>
              </DropdownMenu>
            </div>
          );
        },
      },
    ];
  }, [openEditTemplate, selectedTemplate, templateById]);

  return (
    <div className="h-full min-h-0">
      <div className="relative h-full overflow-hidden bg-background">
        <div
          className="h-full overflow-auto transition-all duration-200 ease-in-out"
          style={{
            marginRight: selectedTemplate ? `${POLICY_SIDEBAR_WIDTH}px` : '0px',
          }}
        >
          <div className="flex h-full min-h-0 flex-col">
            <div className="flex h-12 w-full items-center gap-2 border-b border-b-black/[0.09] p-2">
              <div className="flex h-7 shrink-0 items-center gap-1.5 overflow-hidden rounded-lg py-1.5 pl-1 pr-1.5">
                <div className="flex size-5 items-center justify-center rounded-md">
                  <Page2Icon className="size-3 text-[#202020]" width={12} height={12} />
                </div>
                <span className="whitespace-nowrap text-xs font-medium leading-4 text-[#202020]">
                  Shared policies
                </span>
              </div>
              <div className="min-w-0 flex-1">
                <ToolbarSearch
                  value={searchQuery}
                  onChange={setSearchQuery}
                  placeholder="Search shared policies"
                />
              </div>
              <div className="shrink-0">
                <UIButton
                  className="h-7"
                  size="sm"
                  leftIcon={<Plus />}
                  onClick={startCreateTemplateFlow}
                >
                  Create shared policy
                </UIButton>
              </div>
            </div>
            <div className="min-h-0 flex-1 px-2 pt-2">
              <Table<SharedPolicyTableRow>
                data={paginatedRows}
                rowKey="id"
                columns={tableColumns}
                loading={isLoading}
                onRowClick={(row) => {
                  const template = templateById[row.id];
                  if (template) handleRowClick(template);
                }}
                emptyContent={
                  <div className="flex flex-col items-center justify-center gap-2 py-16">
                    <SearchX className="h-8 w-8 text-muted-foreground" />
                    <p className="text-sm font-medium">
                      {searchQuery ? 'No results found' : 'No shared policies found'}
                    </p>
                    <p className="text-xs text-muted-foreground">
                      {searchQuery
                        ? 'Try adjusting your search terms'
                        : 'Create your first shared policy template to get started.'}
                    </p>
                  </div>
                }
                pagination={
                  <PaginationWrapper
                    currentPage={currentPage}
                    totalPages={totalPages}
                    rowsPerPage={ROWS_PER_PAGE}
                    totalFiltered={tableRows.length}
                    onPageChange={(page) => {
                      const clampedPage = Math.min(Math.max(1, page), totalPages);
                      setCurrentPage(clampedPage);
                    }}
                    onRowsPerPageChange={() => {}}
                    entitySingular="shared policy"
                    entityPlural="shared policies"
                  />
                }
              />
            </div>
          </div>
        </div>

        {/* Sidebar - fixed to viewport edge, positioned to the left of Atlas if it's open */}
        {selectedTemplate && (
          <div
            className="fixed top-0 bottom-0 bg-background-secondary border-l border-border shadow-2xl z-40 transition-all duration-200 ease-in-out"
            style={{
              right: isAtlasSidebarOpen ? `${atlasSidebarWidth}px` : '0px',
              width: `${POLICY_SIDEBAR_WIDTH}px`,
            }}
          >
            <SharedPolicySidebar
              template={selectedTemplate}
              onClose={handleCloseSidebar}
              onAttachClick={() => handleOpenAttachDialog(selectedTemplate.id)}
              variant="full"
              showEditButton={true}
            />
          </div>
        )}
      </div>

      {/* Create / Edit dialog */}
      <Dialog open={showDialog} onOpenChange={handleDialogOpenChange}>
        <DialogContent
          className={
            dialogStep === SharedPolicyDialogStep.METADATA
              ? 'sm:max-w-[600px]'
              : 'max-w-5xl h-[90vh]'
          }
        >
          <DialogHeader>
            <DialogTitle>{editingTemplate ? 'Edit template' : 'New shared policy'}</DialogTitle>
          </DialogHeader>
          {dialogStep === SharedPolicyDialogStep.METADATA ? (
            <div className="space-y-4 mt-4 max-h-[60vh] overflow-auto pr-2">
              <div className="space-y-2">
                <Label>Name</Label>
                <Input
                  value={name}
                  onChange={(e) => setName(e.target.value)}
                  placeholder="Policy name"
                  className="bg-background"
                />
              </div>
              <div className="space-y-2">
                <Label>Description</Label>
                <Textarea
                  value={description}
                  onChange={(e) => setDescription(e.target.value)}
                  placeholder="Short description (optional)"
                  rows={3}
                  className="bg-background"
                />
              </div>
              <div className="space-y-2">
                <Label>Policy type</Label>
                <Select
                  value={policyType || undefined}
                  onValueChange={(v) => setPolicyType(v as SharedPolicyType)}
                >
                  <SelectTrigger className="bg-background">
                    <SelectValue placeholder="Select policy type" />
                  </SelectTrigger>
                  <SelectContent>
                    {SHARED_POLICY_TYPES.map((t) => (
                      <SelectItem key={t} value={t}>
                        {t}
                      </SelectItem>
                    ))}
                  </SelectContent>
                </Select>
                {currentTeam?.name && (
                  <p className="text-xs text-muted-foreground">
                    This policy will be created in team: {currentTeam.name}
                  </p>
                )}
              </div>
              <div className="space-y-2">
                <Label>Runtime Condition</Label>
                <Input
                  value={runtimeConditionExpr}
                  onChange={(e) => setRuntimeConditionExpr(e.target.value)}
                  placeholder="plan == 'enterprise'"
                  className="bg-background font-mono text-sm"
                />
                <p className="text-xs text-muted-foreground">
                  Jinja2 expression evaluated against the variable store at runtime. Leave empty to
                  always include this policy.
                </p>
              </div>
              <div className="flex justify-end gap-2">
                <Button variant="outline" onClick={() => setShowDialog(false)} className="h-10">
                  Cancel
                </Button>
                <Button
                  onClick={handleContinueFromMetadata}
                  disabled={!name || !policyType}
                  className="h-10"
                >
                  Continue
                </Button>
              </div>
            </div>
          ) : (
            <div className="flex flex-col h-[calc(90vh-80px)] overflow-hidden">
              {/* Version selector */}
              <div className="flex items-center gap-2 mb-3 flex-shrink-0">
                <Select value={selectedVersionView} onValueChange={setSelectedVersionView}>
                  <SelectTrigger className="w-[200px]">
                    <SelectValue />
                  </SelectTrigger>
                  <SelectContent>
                    <SelectItem value={VersionViewType.DRAFT}>Draft (editable)</SelectItem>
                    {versions.map((v) => {
                      const isComputing = isComputingVersion === v.id;
                      const hasComputed = Boolean(
                        v.computed && Object.keys(v.computed || {}).length > 0,
                      );
                      const hasError = v.computed?.status === 'failed';
                      const ms =
                        typeof v.created_at === 'string' ? Date.parse(v.created_at) : v.created_at;
                      return (
                        <SelectItem key={v.id} value={v.id}>
                          {`${v.version != null ? `v${v.version}` : 'Draft'} - ${formatDate(ms || Date.now())}`}
                          {isComputing && ' (Computing...)'}
                          {!isComputing && hasError && ' (Failed)'}
                          {!isComputing && !hasComputed && !hasError && ' (Pending)'}
                        </SelectItem>
                      );
                    })}
                  </SelectContent>
                </Select>
                {selectedVersionView !== VersionViewType.DRAFT && (
                  <div className="text-xs text-muted-foreground">(Read-only)</div>
                )}
                {isComputingVersion && (
                  <div className="text-xs text-yellow-500">Computing metadata...</div>
                )}
              </div>

              {/* Editor or version preview */}
              <div className="flex-1 overflow-auto">
                {selectedVersionView === VersionViewType.DRAFT ? (
                  <MarkdownEditor
                    key={editingTemplate ? editingTemplate.id : 'new'}
                    value={localBlocks}
                    onChange={(v) => {
                      editorBlocksRef.current = v;
                    }}
                    minHeight="calc(90vh - 200px)"
                    allowCreateCodeBlock={false}
                    allowTestCaseGeneration={false}
                  />
                ) : selectedVersion ? (
                  <MarkdownEditor
                    key={`version-${selectedVersion.id}`}
                    value={selectedVersion.blocks_snapshot?.blocks || []}
                    onChange={() => {}}
                    minHeight="calc(90vh - 200px)"
                    disabled
                    allowCreateCodeBlock={false}
                    allowTestCaseGeneration={false}
                  />
                ) : null}
              </div>

              {/* Footer with back and action buttons */}
              <div className="flex justify-between gap-2 border-t pt-4 flex-shrink-0">
                <div className="flex gap-2">
                  <Button
                    variant="outline"
                    onClick={() => setDialogStep(SharedPolicyDialogStep.METADATA)}
                    className="h-10"
                  >
                    ← Back to Config
                  </Button>
                </div>
                {selectedVersionView === VersionViewType.DRAFT && (
                  <div className="flex gap-2">
                    <Button
                      onClick={handleSaveDraft}
                      disabled={
                        !editingTemplate || !name || !(policyType || editingTemplate?.policy_type)
                      }
                      className="h-10"
                    >
                      Save
                    </Button>
                    <Button
                      variant="outline"
                      onClick={handlePublish}
                      disabled={
                        !editingTemplate ||
                        !name ||
                        !(policyType || editingTemplate?.policy_type) ||
                        Boolean(isComputingVersion)
                      }
                      className="h-10"
                    >
                      <UploadCloud className="mr-2 h-4 w-4" />
                      {isComputingVersion ? 'Computing...' : 'Publish'}
                    </Button>
                  </div>
                )}
              </div>
            </div>
          )}
        </DialogContent>
      </Dialog>

      {/* Delete Confirmation Dialog */}
      <Dialog open={showDeleteDialog} onOpenChange={setShowDeleteDialog}>
        <DialogContent className="max-w-lg">
          <DialogHeader>
            <DialogTitle>Delete Shared Policy</DialogTitle>
            <DialogDescription>
              Are you sure you want to delete "{templateToDelete?.name}"? This shared policy is
              being used by:
            </DialogDescription>
          </DialogHeader>
          <div className="py-4 space-y-4">
            {templateToDelete && (
              <>
                {/* Show team */}
                {templateToDelete.team_id && (
                  <div>
                    <p className="text-sm font-medium mb-2">Team:</p>
                    <div className="text-sm text-muted-foreground border rounded-md p-3 bg-muted/30">
                      {myTeams.find((t) => t.id === templateToDelete.team_id)?.name ||
                        'Unknown Team'}
                    </div>
                  </div>
                )}

                {/* Show attached agents */}
                <div>
                  <p className="text-sm font-medium mb-2">
                    Attached Agents (
                    {templateToDelete.attached_agents?.length ||
                      templateToDelete.attached_agents_count ||
                      0}
                    ):
                  </p>
                  <div className="max-h-32 overflow-y-auto border rounded-md p-3 bg-muted/30">
                    {templateToDelete.attached_agents &&
                    templateToDelete.attached_agents.length > 0 ? (
                      <div className="space-y-1">
                        {templateToDelete.attached_agents.map((agent) => (
                          <div key={agent.agent_id} className="text-sm">
                            <span className="font-medium">{agent.agent_name}</span>
                            {agent.pinned_version_number && (
                              <span className="text-muted-foreground ml-2">
                                (v
                                {agent.pinned_version_number})
                              </span>
                            )}
                          </div>
                        ))}
                      </div>
                    ) : (
                      <p className="text-sm text-muted-foreground italic">No agents attached</p>
                    )}
                  </div>
                </div>

                <div className="rounded-md bg-destructive/10 border border-destructive/20 p-3">
                  <p className="text-sm text-destructive">
                    <strong>Warning:</strong> This action cannot be undone. All agents using this
                    policy will need to be reconfigured.
                  </p>
                </div>
              </>
            )}
          </div>
          <DialogFooter>
            <Button
              variant="outline"
              onClick={() => {
                setShowDeleteDialog(false);
                setTemplateToDelete(null);
              }}
              disabled={deleteTemplate.isPending}
            >
              Cancel
            </Button>
            <Button
              variant="destructive"
              onClick={async () => {
                if (!templateToDelete) return;
                try {
                  await deleteTemplate.mutateAsync(templateToDelete.id);
                  setShowDeleteDialog(false);
                  setTemplateToDelete(null);
                  refetch();
                  toast.success('Policy deleted successfully');
                } catch (error) {
                  const message =
                    error instanceof Error ? error.message : 'Failed to delete policy';
                  toast.error(message);
                }
              }}
              disabled={deleteTemplate.isPending}
            >
              {deleteTemplate.isPending ? 'Deleting...' : 'Delete Policy'}
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>

      {/* Attach Agent Dialog */}
      {attachTemplate && (
        <AttachAgentDialog
          isOpen={showAttachDialog}
          onOpenChange={setShowAttachDialog}
          template={attachTemplate}
          versions={attachVersions}
        />
      )}
    </div>
  );
};

export default SharedPoliciesPage;
