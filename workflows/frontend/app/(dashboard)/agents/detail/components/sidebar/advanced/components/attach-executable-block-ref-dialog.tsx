'use client';

import { useEffect, useMemo, useState } from 'react';
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
  DialogClose,
} from '@/components/ui/dialog';
import { Input } from '@/components/ui/input';
import { Button } from '@/components/ui/button';
import { useAtom, useAtomValue } from 'jotai';
import { activeOrgTokenAtom } from '@/jotai/auth';
import { selectedAgentAtom, activeFileAtom } from '@/jotai/agents';
import { toast } from 'sonner';
import { useActiveTeamHeader } from '@/hooks/useTeams';
import {
  listSharedCodeTemplates,
  listSharedCodeVersions,
} from '@/app/(dashboard)/code_blocks/actions';
import { PaginationWrapper } from '@/components/ui/pagination';
import {
  SharedCodeKind,
  PublishStatus,
  type SharedCodeTemplate,
  type SharedCodeVersion,
  type PaginatedResponse,
} from '@/app/(dashboard)/code_blocks/types';
import { attachExecutableBlockRef } from '../../../../../actions';
import { formatDate } from '@/lib/formatters/formatDate';
import { getTotalFiltered } from './getTotalFiltered';

type Props = {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  initialTemplateId?: string | null;
};

const ITEMS_PER_PAGE = 5;

const AttachExecutableBlockRefDialog = ({ open, onOpenChange, initialTemplateId }: Props) => {
  const accessToken = useAtomValue(activeOrgTokenAtom);
  const teamId = useActiveTeamHeader();
  const [selectedAgent, setSelectedAgent] = useAtom(selectedAgentAtom);
  const [activeFile, setActiveFile] = useAtom(activeFileAtom);

  // Templates state
  const [templateSearch, setTemplateSearch] = useState('');
  const [templatesPage, setTemplatesPage] = useState(1);
  const [templatesData, setTemplatesData] = useState<PaginatedResponse<SharedCodeTemplate> | null>(
    null,
  );
  const [templatesLoading, setTemplatesLoading] = useState(false);

  // Selection state
  const [selectedTemplateId, setSelectedTemplateId] = useState<string | null>(null);
  const [versionsPage, setVersionsPage] = useState(1);
  const [versionsData, setVersionsData] = useState<PaginatedResponse<SharedCodeVersion> | null>(
    null,
  );
  const [versionsLoading, setVersionsLoading] = useState(false);
  const [selectedVersionId, setSelectedVersionId] = useState<string | null>(null);

  // Reset when dialog opens/closes
  useEffect(() => {
    if (open) {
      setTemplatesPage(1);
      setVersionsPage(1);
      setSelectedVersionId(null);
      setTemplateSearch('');
      setSelectedTemplateId(initialTemplateId || null);
    } else {
      setTemplatesData(null);
      setVersionsData(null);
    }
  }, [open, initialTemplateId]);

  // Fetch templates (executable_block only)
  useEffect(() => {
    let isCancelled = false;
    async function run() {
      if (!open || !accessToken) return;
      try {
        setTemplatesLoading(true);
        const res = await listSharedCodeTemplates(accessToken, {
          page: templatesPage,
          items_per_page: ITEMS_PER_PAGE,
          search: templateSearch || undefined,
          kind: SharedCodeKind.EXECUTABLE_BLOCK,
          include_inactive: false,
          team_id: teamId,
        });
        if (!isCancelled) setTemplatesData(res);
      } catch (e: any) {
        if (!isCancelled) toast.error(e?.message || 'Failed to load templates');
      } finally {
        if (!isCancelled) setTemplatesLoading(false);
      }
    }
    run();
    return () => {
      isCancelled = true;
    };
  }, [open, accessToken, templateSearch, templatesPage, teamId]);

  // Fetch versions for selected template (published only)
  useEffect(() => {
    let isCancelled = false;
    async function run() {
      if (!open || !accessToken || !selectedTemplateId) {
        setVersionsData(null);
        return;
      }
      try {
        setVersionsLoading(true);
        const res = await listSharedCodeVersions(accessToken, selectedTemplateId, {
          page: versionsPage,
          items_per_page: ITEMS_PER_PAGE,
          status: PublishStatus.PUBLISHED,
        });
        if (!isCancelled) setVersionsData(res);
      } catch (e: any) {
        if (!isCancelled) toast.error(e?.message || 'Failed to load versions');
      } finally {
        if (!isCancelled) setVersionsLoading(false);
      }
    }
    run();
    return () => {
      isCancelled = true;
    };
  }, [open, accessToken, selectedTemplateId, versionsPage]);

  const canAttach = useMemo(
    () => Boolean(accessToken && selectedAgent?.id && selectedVersionId),
    [accessToken, selectedAgent?.id, selectedVersionId],
  );

  const handleAttach = async () => {
    if (!canAttach || !selectedAgent || !accessToken || !selectedVersionId) return;
    try {
      const updated = await attachExecutableBlockRef(
        accessToken,
        selectedAgent.id,
        selectedVersionId,
      );
      setSelectedAgent(updated);
      // Auto-select the newly attached block by name (template name)
      // Prefer the server-returned ref to avoid pagination/search gaps
      const serverTemplateName = updated.executable_code_block_refs?.find(
        (r) => r.template_id === selectedTemplateId,
      )?.template_name;
      const attachedTemplateName =
        serverTemplateName ||
        (templatesData?.results || []).find((t) => t.id === selectedTemplateId)?.name;
      if (attachedTemplateName) {
        setActiveFile((prev) => ({ ...prev, section: attachedTemplateName }));
      }
      toast.success('Executable code attached');
      onOpenChange(false);
    } catch (e: any) {
      toast.error(e?.message || 'Failed to attach code');
    }
  };

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="sm:max-w-[720px] max-h-[90vh] flex flex-col">
        <DialogHeader className="border-b pb-3">
          <DialogTitle>Attach Shared Code</DialogTitle>
          <DialogDescription>
            Select an Executable Code template and a published version to attach
          </DialogDescription>
        </DialogHeader>

        <div className="grid grid-cols-1 md:grid-cols-2 gap-4 py-4 overflow-auto">
          {/* Templates */}
          <div className="flex flex-col gap-3">
            <div className="flex items-center justify-between">
              <div className="font-medium">Templates</div>
              <div className="text-xs text-muted-foreground">Template: Executable Block</div>
            </div>
            <Input
              placeholder="Search templates..."
              value={templateSearch}
              onChange={(e) => {
                setTemplatesPage(1);
                setTemplateSearch(e.target.value);
              }}
            />
            <div className="border rounded-md divide-y overflow-hidden">
              {templatesLoading && (
                <div className="p-3 text-sm text-muted-foreground">Loading…</div>
              )}
              {!templatesLoading && (templatesData?.results?.length || 0) === 0 && (
                <div className="p-3 text-sm text-muted-foreground">No templates</div>
              )}
              {(templatesData?.results || []).map((t) => (
                <label
                  key={t.id}
                  className={`p-3 flex items-center gap-3 cursor-pointer hover:bg-muted/50 ${selectedTemplateId === t.id ? 'bg-muted/50' : ''}`}
                >
                  <input
                    type="radio"
                    name="template"
                    className="accent-primary"
                    checked={selectedTemplateId === t.id}
                    onChange={() => {
                      setSelectedTemplateId(t.id);
                      setSelectedVersionId(null);
                      setVersionsPage(1);
                    }}
                  />
                  <div className="flex flex-col">
                    <div className="text-sm font-medium">{t.name}</div>
                    <div className="text-xs text-muted-foreground">
                      Last updated: {formatDate(t.updated_at)}
                    </div>
                  </div>
                </label>
              ))}
            </div>
            <PaginationWrapper
              size="sm"
              currentPage={templatesData?.pagination?.page || templatesPage}
              totalPages={templatesData?.pagination?.pages || 1}
              onPageChange={setTemplatesPage}
              rowsPerPage={ITEMS_PER_PAGE}
              onRowsPerPageChange={() => {}}
              totalFiltered={getTotalFiltered(templatesData)}
              entitySingular="template"
              entityPlural="templates"
            />
          </div>

          {/* Versions */}
          <div className="flex flex-col gap-3">
            <div className="flex items-center justify-between">
              <div className="font-medium">Published Versions</div>
              <div className="text-xs text-muted-foreground">Select one</div>
            </div>
            <div className="border rounded-md divide-y overflow-hidden min-h-[200px]">
              {!selectedTemplateId && (
                <div className="p-3 text-sm text-muted-foreground">Select a template</div>
              )}
              {selectedTemplateId && versionsLoading && (
                <div className="p-3 text-sm text-muted-foreground">Loading…</div>
              )}
              {selectedTemplateId &&
                !versionsLoading &&
                (versionsData?.results?.length || 0) === 0 && (
                  <div className="p-3 text-sm text-muted-foreground">No published versions</div>
                )}
              {(versionsData?.results || []).map((v) => (
                <label
                  key={v.id}
                  className={`p-3 flex items-center gap-3 cursor-pointer hover:bg-muted/50 ${selectedVersionId === v.id ? 'bg-muted/50' : ''}`}
                >
                  <input
                    type="radio"
                    name="version"
                    className="accent-primary"
                    checked={selectedVersionId === v.id}
                    onChange={() => setSelectedVersionId(v.id)}
                  />
                  <div className="flex flex-col">
                    <div className="text-sm font-medium">
                      v{v.version} · {v.status}
                    </div>
                    <div className="text-xs text-muted-foreground">
                      {v.created_by_name ? `By ${v.created_by_name}` : ''}{' '}
                      {formatDate(v.created_at)}
                    </div>
                  </div>
                </label>
              ))}
            </div>
            <PaginationWrapper
              size="sm"
              currentPage={versionsData?.pagination?.page || versionsPage}
              totalPages={versionsData?.pagination?.pages || 1}
              onPageChange={setVersionsPage}
              rowsPerPage={ITEMS_PER_PAGE}
              onRowsPerPageChange={() => {}}
              totalFiltered={getTotalFiltered(versionsData)}
              entitySingular="version"
              entityPlural="versions"
            />
          </div>
        </div>

        <DialogFooter className="border-t pt-3">
          <DialogClose asChild>
            <Button variant="ghost">Cancel</Button>
          </DialogClose>
          <Button onClick={handleAttach} disabled={!canAttach}>
            Attach
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
};

export default AttachExecutableBlockRefDialog;
