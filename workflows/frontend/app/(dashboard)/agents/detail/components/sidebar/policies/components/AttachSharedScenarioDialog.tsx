'use client';

import { useState, useMemo, useCallback } from 'react';
import { useAtomValue } from 'jotai';
import { useQuery, keepPreviousData } from '@tanstack/react-query';
import { activeOrgTokenAtom } from '@/jotai/auth';
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from '@/components/ui/dialog';
import { Button } from '@/components/ui/button';
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from '@/components/ui/select';
import { Label } from '@/components/ui/label';
import { Skeleton } from '@/components/ui/skeleton';
import {
  useAttachSharedPolicy as useAttachSharedPolicyMutation,
  QUERY_KEYS,
} from '@/app/(dashboard)/shared_policies/page.state';
import { getTemplateVersions } from '@/app/(dashboard)/shared_policies/actions';
import type {
  SharedPolicyTemplate,
  SharedPolicyVersion,
} from '@/app/(dashboard)/shared_policies/types';
import { getAttachableTemplates } from '@/app/(dashboard)/shared_policies/utils';
import { AlertCircle, Loader2, Check } from 'lucide-react';
import { Alert, AlertDescription } from '@/components/ui/alert';
import { cn } from '@/lib/utils';
import { useToast } from '@/hooks/use-toast';
import { Badge } from '@/components/ui/badge';
import { RadioGroup, RadioGroupItem } from '@/components/ui/radio-group';

interface AttachSharedScenarioDialogProps {
  isOpen: boolean;
  onOpenChange: (open: boolean) => void;
  templates: SharedPolicyTemplate[];
  isLoadingTemplates?: boolean;
  agentId: string;
  activeTeamId: string | null | undefined; // Current team context for filtering
  localScenarioNames: Set<string>; // To prevent collisions with local scenarios
  attachedTemplateIds: Set<string>; // Already attached templates
  onSuccess?: () => void; // Callback to refresh agent data after successful attach
}

export const AttachSharedScenarioDialog = ({
  isOpen,
  onOpenChange,
  templates,
  isLoadingTemplates,
  agentId,
  activeTeamId,
  localScenarioNames,
  attachedTemplateIds,
  onSuccess,
}: AttachSharedScenarioDialogProps) => {
  const accessToken = useAtomValue(activeOrgTokenAtom);
  const attachMutation = useAttachSharedPolicyMutation();
  const { toast } = useToast();

  // Filter templates using shared utility function
  const attachableTemplates = useMemo(() => {
    return getAttachableTemplates(templates, activeTeamId, attachedTemplateIds, localScenarioNames);
  }, [templates, activeTeamId, attachedTemplateIds, localScenarioNames]);

  // Prefetch all versions when dialog opens
  const templateIds = useMemo(() => attachableTemplates.map((t) => t.id), [attachableTemplates]);
  const { data: versionsByTemplate, isLoading: isLoadingVersions } = useQuery({
    queryKey: [QUERY_KEYS.VERSIONS, 'batch', accessToken, templateIds],
    queryFn: async () => {
      if (!accessToken || templateIds.length === 0) return {};
      const results = await Promise.all(
        templateIds.map(async (id) => {
          try {
            const versions = await getTemplateVersions(accessToken, id);
            return { id, versions };
          } catch {
            return { id, versions: [] as SharedPolicyVersion[] };
          }
        }),
      );
      return results.reduce(
        (acc, { id, versions }) => {
          acc[id] = versions;
          return acc;
        },
        {} as Record<string, SharedPolicyVersion[]>,
      );
    },
    enabled: isOpen && !!accessToken && templateIds.length > 0,
    staleTime: 5 * 60 * 1000, // Cache for 5 minutes
    placeholderData: keepPreviousData,
  });

  // Selection state
  const [selectedTemplateIds, setSelectedTemplateIds] = useState<string[]>([]);
  const [perTemplateSelection, setPerTemplateSelection] = useState<
    Record<string, { mode: 'latest' | 'pinned'; versionId?: string }>
  >({});

  const resetState = useCallback(() => {
    setSelectedTemplateIds([]);
    setPerTemplateSelection({});
  }, []);

  // Helper: Get versions for a template
  const getVersionsForTemplate = useCallback(
    (templateId: string): SharedPolicyVersion[] => {
      if (versionsByTemplate?.[templateId]) return versionsByTemplate[templateId];
      // Fallback to pre-loaded data from template prop
      const template = attachableTemplates.find((t) => t.id === templateId);
      if (!template) return [];
      return Array.isArray(template.versions)
        ? template.versions.filter(
            (v): v is SharedPolicyVersion => v !== null && typeof v === 'object',
          )
        : [];
    },
    [versionsByTemplate, attachableTemplates],
  );

  const toggleTemplate = useCallback((templateId: string, disabled: boolean) => {
    setSelectedTemplateIds((prev) => {
      const exists = prev.includes(templateId);

      // Always allow deselection, even if disabled
      if (exists) {
        const next = prev.filter((id) => id !== templateId);
        // Remove config
        setPerTemplateSelection((cfg) => {
          const { [templateId]: _removed, ...rest } = cfg;
          return rest;
        });
        return next;
      }

      // Only allow selection if not disabled
      if (disabled) return prev;

      // Default to latest mode; pinned version can be picked later
      setPerTemplateSelection((cfg) => ({
        ...cfg,
        [templateId]: { mode: 'latest' as const },
      }));
      return [...prev, templateId];
    });
  }, []);

  const updateTemplateMode = useCallback((templateId: string, mode: 'latest' | 'pinned') => {
    setPerTemplateSelection((cfg) => {
      const prev = cfg[templateId] || { mode: 'latest' as const };
      // When switching to latest, drop versionId completely
      if (mode === 'latest') {
        return { ...cfg, [templateId]: { mode: 'latest' as const } };
      }
      // When switching to pinned, keep previous versionId if available
      return {
        ...cfg,
        [templateId]: { mode: 'pinned' as const, versionId: prev.versionId },
      };
    });
  }, []);

  const updateTemplateVersion = useCallback((templateId: string, versionId: string) => {
    setPerTemplateSelection((cfg) => {
      const prev = cfg[templateId] || { mode: 'pinned' as const };
      return { ...cfg, [templateId]: { ...prev, mode: 'pinned', versionId } };
    });
  }, []);

  const getLatestVersionId = (versions?: SharedPolicyVersion[] | null): string | undefined => {
    if (!versions || versions.length === 0) return undefined;
    // Always sort to find the actual latest version by version number
    const max = [...versions].sort((a, b) => (b.version as number) - (a.version as number))[0];
    return max?.id;
  };

  const isSubmitDisabled = useMemo(() => {
    if (!accessToken || attachMutation.isPending || isLoadingVersions) return true;
    if (selectedTemplateIds.length === 0) return true;
    // Ensure all selected templates have a resolvable version id
    for (const tplId of selectedTemplateIds) {
      const tpl = attachableTemplates.find((t) => t.id === tplId);
      const selection = perTemplateSelection[tplId];
      if (!tpl) return true;

      const versions = getVersionsForTemplate(tplId);
      const hasPublished = versions.length > 0;
      if (!hasPublished) return true;
      if (selection?.mode === 'pinned' && !selection.versionId) return true;
    }
    return false;
  }, [
    accessToken,
    attachMutation.isPending,
    isLoadingVersions,
    selectedTemplateIds,
    perTemplateSelection,
    attachableTemplates,
    getVersionsForTemplate,
  ]);

  const handleSubmit = async () => {
    if (!accessToken || selectedTemplateIds.length === 0) return;

    try {
      // Attach all selected templates in parallel using allSettled for graceful partial failures
      const results = await Promise.allSettled(
        selectedTemplateIds.map(async (tplId) => {
          const tpl = attachableTemplates.find((t) => t.id === tplId);
          if (!tpl) throw new Error(`Template ${tplId} not found`);

          const selection = perTemplateSelection[tplId] || {
            mode: 'latest' as const,
          };

          // Use helper to get versions with fallback
          const versions = getVersionsForTemplate(tplId);

          const versionId =
            selection.mode === 'pinned' ? selection.versionId : getLatestVersionId(versions);

          if (!versionId) throw new Error(`No version found for template ${tpl.name}`);

          await attachMutation.mutateAsync({
            agent_id: agentId,
            template_id: tplId,
            version_id: versionId,
          });

          // Return template info for success tracking
          return { templateId: tplId, templateName: tpl.name };
        }),
      );

      // Separate successes and failures with proper type handling
      const successful = results.filter(
        (r): r is PromiseFulfilledResult<{ templateId: string; templateName: string }> =>
          r.status === 'fulfilled',
      );
      const failed = results.filter((r): r is PromiseRejectedResult => r.status === 'rejected');

      // Show appropriate feedback
      if (failed.length === 0) {
        // All succeeded
        toast({
          title: 'Success',
          description: `${successful.length} scenario${successful.length > 1 ? 's' : ''} attached successfully`,
        });
      } else if (successful.length > 0) {
        // Partial success
        toast({
          title: 'Partial Success',
          description: `${successful.length} attached, ${failed.length} failed. Check console for details.`,
          variant: 'default',
        });
        // Log failures for debugging - need to match failed results to original template IDs
        // Since we don't have template info in failed results, log with indices into results array
        results.forEach((result, idx) => {
          if (result.status === 'rejected') {
            const templateId = selectedTemplateIds[idx];
            const template = attachableTemplates.find((t) => t.id === templateId);
            console.error(
              `Failed to attach template "${template?.name || templateId}":`,
              result.reason,
            );
          }
        });
      } else {
        // All failed
        toast({
          title: 'Error',
          description: `Failed to attach scenarios. ${failed[0]?.reason?.message || 'Unknown error'}`,
          variant: 'destructive',
        });
        // Don't close or reset on total failure
        return;
      }

      // Trigger agent refetch if any succeeded
      if (successful.length > 0) {
        onSuccess?.();
      }

      // Reset and close
      resetState();
      onOpenChange(false);
    } catch (error) {
      // Unexpected error (shouldn't reach here with allSettled)
      console.error('Unexpected error in handleSubmit:', error);
      toast({
        title: 'Error',
        description: error instanceof Error ? error.message : 'An unexpected error occurred',
        variant: 'destructive',
      });
    }
  };

  const handleOpenChange = (open: boolean) => {
    if (!open) {
      // Reset state when closing
      resetState();
    }
    onOpenChange(open);
  };

  return (
    <Dialog open={isOpen} onOpenChange={handleOpenChange}>
      <DialogContent className="max-w-md">
        <DialogHeader>
          <DialogTitle>Attach Shared Scenario</DialogTitle>
          <DialogDescription>
            Select one or more shared scenario templates to attach to this agent
          </DialogDescription>
        </DialogHeader>

        <div className="space-y-4 py-2">
          {/* Loading State */}
          {(isLoadingTemplates || isLoadingVersions) && (
            <div className="space-y-3">
              <div className="flex items-center gap-2 text-sm text-muted-foreground">
                <Loader2 className="h-4 w-4 animate-spin" />
                {isLoadingTemplates ? 'Loading templates...' : 'Loading version data...'}
              </div>
              <div className="space-y-2">
                {[1, 2, 3].map((i) => (
                  <div key={i} className="flex items-center gap-3 p-3 rounded-lg border">
                    <Skeleton className="h-4 w-4 rounded" />
                    <div className="flex-1 space-y-2">
                      <Skeleton className="h-4 w-32" />
                      <Skeleton className="h-3 w-16" />
                    </div>
                  </div>
                ))}
              </div>
            </div>
          )}

          {/* Empty State */}
          {!isLoadingTemplates && !isLoadingVersions && attachableTemplates.length === 0 && (
            <Alert>
              <AlertCircle className="h-4 w-4" />
              <AlertDescription>
                {templates.length === 0
                  ? 'No shared scenarios available. Create one in the Shared Policies page.'
                  : 'All shared scenarios are already attached or have naming conflicts with local scenarios.'}
              </AlertDescription>
            </Alert>
          )}

          {/* Template List */}
          {!isLoadingTemplates && !isLoadingVersions && attachableTemplates.length > 0 && (
            <div className="space-y-2 max-h-80 overflow-y-auto">
              {attachableTemplates.map((template) => {
                const versions = getVersionsForTemplate(template.id);
                const hasPublished = versions.length > 0;
                const isSelected = selectedTemplateIds.includes(template.id);
                const isDisabled = !hasPublished;
                const selection = perTemplateSelection[template.id] || {
                  mode: 'latest' as const,
                };
                const latestVersionId = getLatestVersionId(versions);

                return (
                  <div
                    key={template.id}
                    className={cn(
                      'rounded-lg border transition-all',
                      isDisabled && 'opacity-50',
                      isSelected && 'border-blue-500 ring-1 ring-blue-500/20',
                      !isSelected && !isDisabled && 'hover:border-blue-300',
                    )}
                  >
                    <div
                      className={cn('flex items-center gap-3 p-3', !isDisabled && 'cursor-pointer')}
                      onClick={() => !isDisabled && toggleTemplate(template.id, isDisabled)}
                    >
                      <div
                        className={cn(
                          'flex items-center justify-center h-5 w-5 rounded border-2 transition-colors shrink-0',
                          isSelected ? 'bg-blue-500 border-blue-500 text-white' : 'border-blue-300',
                        )}
                      >
                        {isSelected && <Check className="h-3 w-3" />}
                      </div>
                      <div className="flex-1 min-w-0">
                        <div className="flex items-center gap-2">
                          <span className="font-medium text-sm truncate">{template.name}</span>
                          {hasPublished ? (
                            <Badge className="text-xs shrink-0 bg-blue-100 text-blue-700 hover:bg-blue-100">
                              {versions.length} version
                              {versions.length !== 1 && 's'}
                            </Badge>
                          ) : (
                            <Badge
                              variant="outline"
                              className="text-xs text-muted-foreground shrink-0"
                            >
                              No versions
                            </Badge>
                          )}
                        </div>
                        {isDisabled && (
                          <p className="text-xs text-muted-foreground mt-1">
                            Publish a version to attach this scenario
                          </p>
                        )}
                      </div>
                    </div>

                    {/* Version Selection */}
                    {isSelected && hasPublished && (
                      <div
                        className="px-3 pb-3 pt-0 space-y-3"
                        onClick={(e) => e.stopPropagation()}
                      >
                        <div className="border-t pt-3">
                          <RadioGroup
                            value={selection.mode}
                            onValueChange={(val) =>
                              updateTemplateMode(template.id, val as 'latest' | 'pinned')
                            }
                            className="gap-2"
                          >
                            <div className="flex items-center space-x-2">
                              <RadioGroupItem value="latest" id={`${template.id}-latest`} />
                              <Label
                                htmlFor={`${template.id}-latest`}
                                className="text-sm font-normal cursor-pointer"
                              >
                                Use latest version
                              </Label>
                            </div>
                            <div className="flex items-center space-x-2">
                              <RadioGroupItem value="pinned" id={`${template.id}-pinned`} />
                              <Label
                                htmlFor={`${template.id}-pinned`}
                                className="text-sm font-normal cursor-pointer"
                              >
                                Pin to specific version
                              </Label>
                            </div>
                          </RadioGroup>
                        </div>
                        {selection.mode === 'pinned' && (
                          <Select
                            value={selection.versionId || ''}
                            onValueChange={(v) => updateTemplateVersion(template.id, v)}
                          >
                            <SelectTrigger className="h-9">
                              <SelectValue placeholder="Select version..." />
                            </SelectTrigger>
                            <SelectContent>
                              {versions.map((ver) => (
                                <SelectItem key={ver.id} value={ver.id}>
                                  Version {ver.version}
                                  {ver.id === latestVersionId && ' (latest)'}
                                </SelectItem>
                              ))}
                            </SelectContent>
                          </Select>
                        )}
                      </div>
                    )}
                  </div>
                );
              })}
            </div>
          )}
        </div>

        <DialogFooter>
          <Button
            variant="outline"
            onClick={() => handleOpenChange(false)}
            disabled={attachMutation.isPending}
          >
            Cancel
          </Button>
          <Button onClick={handleSubmit} disabled={isSubmitDisabled}>
            {attachMutation.isPending
              ? 'Attaching...'
              : selectedTemplateIds.length === 0
                ? 'Attach'
                : `Attach ${selectedTemplateIds.length} Scenario${selectedTemplateIds.length > 1 ? 's' : ''}`}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
};
