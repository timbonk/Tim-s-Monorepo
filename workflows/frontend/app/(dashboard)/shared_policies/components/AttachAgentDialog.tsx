'use client';

import { useState, useMemo, useCallback } from 'react';
import { useAtomValue } from 'jotai';
import { useQuery } from '@tanstack/react-query';
import { activeOrgTokenAtom } from '@/jotai/auth';
import { useAgents, useAgentVersions } from '@/app/(dashboard)/agents/page.state';
import { getAgent } from '@/app/(dashboard)/agents/actions';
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
import { useAttachSharedPolicy } from '../page.state';
import type { SharedPolicyTemplate, SharedPolicyVersion } from '../types';

interface AttachAgentDialogProps {
  isOpen: boolean;
  onOpenChange: (open: boolean) => void;
  template: SharedPolicyTemplate;
  versions: SharedPolicyVersion[];
}

export const AttachAgentDialog = ({
  isOpen,
  onOpenChange,
  template,
  versions,
}: AttachAgentDialogProps) => {
  const accessToken = useAtomValue(activeOrgTokenAtom);
  const { data: agentsData, isLoading: isLoadingAgents } = useAgents();
  const attachMutation = useAttachSharedPolicy();

  const [selectedAgentTemplateId, setSelectedAgentTemplateId] = useState<string>('');
  const [selectedAgentVersionId, setSelectedAgentVersionId] = useState<string>('');
  const [versionMode, setVersionMode] = useState<'latest' | 'pinned'>('latest');
  const [selectedVersionId, setSelectedVersionId] = useState<string>('');

  // Get agents as an array from the response
  const agents = useMemo(() => {
    if (!agentsData) return [];
    // Handle GetAgentTemplatesResponse format
    if (agentsData.agent_templates) return agentsData.agent_templates;
    // Handle array format as fallback
    if (Array.isArray(agentsData)) return agentsData;
    return [];
  }, [agentsData]);

  // Filter out agent templates that already have ALL their versions attached
  // We allow selecting templates that have some versions attached (user can pick different version)
  const availableAgents = useMemo(() => {
    const attachedAgentIds = new Set(template.attached_agents?.map((a) => a.agent_id) || []);
    // Don't filter out templates, just their specific attached agent versions
    return agents;
  }, [agents]);

  // Get latest policy version
  const latestPolicyVersion = useMemo(() => {
    return versions[0] || null;
  }, [versions]);

  // Get selected agent template
  const selectedAgentTemplate = useMemo(() => {
    return availableAgents.find((a) => a.id === selectedAgentTemplateId) || null;
  }, [availableAgents, selectedAgentTemplateId]);

  // Fetch all agent versions for the selected template
  const { data: agentVersionsData, isLoading: isLoadingVersions } = useAgentVersions(
    selectedAgentTemplateId || undefined,
    1, // First page
  );

  // Extract agent versions and filter out already attached ones
  const agentVersions = useMemo(() => {
    if (!agentVersionsData?.agents) return [];
    const attachedAgentIds = new Set(template.attached_agents?.map((a) => a.agent_id) || []);
    // Filter out versions that are already attached
    return agentVersionsData.agents.filter((v) => !attachedAgentIds.has(v.id));
  }, [agentVersionsData, template.attached_agents]);

  // Fetch full agent details to check system_prompt_config.enabled
  const { data: selectedAgent, isLoading: isLoadingSelectedAgent } = useQuery({
    queryKey: ['agent', selectedAgentVersionId, accessToken],
    queryFn: async () => {
      if (!accessToken || !selectedAgentVersionId) return null;
      return await getAgent(accessToken, selectedAgentVersionId, false);
    },
    enabled: !!selectedAgentVersionId && !!accessToken,
  });

  // Check if selected agent has dynamic prompt injection enabled
  const hasDynamicPromptInjection = selectedAgent?.system_prompt_config?.enabled ?? false;

  const isSubmitDisabled =
    !selectedAgentTemplateId ||
    !selectedAgentVersionId ||
    !accessToken ||
    attachMutation.isPending ||
    isLoadingSelectedAgent ||
    !hasDynamicPromptInjection ||
    (versionMode === 'pinned' && !selectedVersionId) ||
    (versionMode === 'latest' && !latestPolicyVersion);

  // Reset form state helper
  const resetFormState = useCallback(() => {
    setSelectedAgentTemplateId('');
    setSelectedAgentVersionId('');
    setVersionMode('latest');
    setSelectedVersionId('');
  }, []);

  const handleSubmit = async () => {
    if (!selectedAgentTemplateId || !selectedAgentVersionId) return;

    // Use latest policy version ID or selected pinned version
    const policyVersionId = versionMode === 'latest' ? latestPolicyVersion?.id : selectedVersionId;

    if (!policyVersionId) return;

    try {
      await attachMutation.mutateAsync({
        agent_id: selectedAgentVersionId,
        template_id: template.id,
        version_id: policyVersionId,
      });

      // Reset and close
      resetFormState();
      onOpenChange(false);
    } catch (error) {
      // Error is handled by the mutation's onError, but log for debugging
      console.error(
        'Failed to attach shared policy:',
        error instanceof Error ? error.message : String(error),
      );
    }
  };

  const handleOpenChange = (open: boolean) => {
    if (!open) {
      // Reset state when closing
      resetFormState();
    }
    onOpenChange(open);
  };

  return (
    <Dialog open={isOpen} onOpenChange={handleOpenChange}>
      <DialogContent className="max-w-md">
        <DialogHeader>
          <DialogTitle>Attach Agent</DialogTitle>
          <DialogDescription>Select an agent to attach to "{template.name}"</DialogDescription>
        </DialogHeader>

        <div className="space-y-4 py-4">
          {/* Agent Template Selector */}
          <div className="space-y-2">
            <Label>Agent</Label>
            {isLoadingAgents ? (
              <Skeleton className="h-10 w-full rounded-md" />
            ) : availableAgents.length === 0 ? (
              <div className="rounded-md border border-dashed p-3 text-sm text-muted-foreground">
                No agents available in this team
              </div>
            ) : (
              <Select
                value={selectedAgentTemplateId}
                onValueChange={(value) => {
                  setSelectedAgentTemplateId(value);
                  // Reset version selection when agent changes
                  setSelectedAgentVersionId('');
                }}
              >
                <SelectTrigger className="bg-background">
                  <SelectValue placeholder="Select an agent..." />
                </SelectTrigger>
                <SelectContent>
                  {availableAgents.map((agent) => (
                    <SelectItem key={agent.id} value={agent.id}>
                      {agent.name || agent.fullName || 'Untitled Agent'}
                    </SelectItem>
                  ))}
                </SelectContent>
              </Select>
            )}
          </div>

          {/* Agent Version Selector */}
          {selectedAgentTemplateId && (
            <div className="space-y-2">
              <Label>Agent Version</Label>
              {isLoadingVersions ? (
                <Skeleton className="h-10 w-full rounded-md" />
              ) : agentVersions.length === 0 ? (
                <div className="rounded-md border border-dashed p-3 text-sm text-muted-foreground">
                  All versions of this agent are already attached
                </div>
              ) : (
                <Select value={selectedAgentVersionId} onValueChange={setSelectedAgentVersionId}>
                  <SelectTrigger className="bg-background">
                    <SelectValue placeholder="Select version..." />
                  </SelectTrigger>
                  <SelectContent>
                    {agentVersions.map((version) => (
                      <SelectItem key={version.id} value={version.id}>
                        {version.version == null
                          ? 'Draft'
                          : `v${version.version}${version.is_live ? ' (Live)' : ''}`}
                      </SelectItem>
                    ))}
                  </SelectContent>
                </Select>
              )}
            </div>
          )}

          {/* Policy Version Selection */}
          {selectedAgentTemplateId && selectedAgentVersionId && (
            <div className="space-y-2">
              <Label>Policy Version</Label>
              <Select
                value={versionMode}
                onValueChange={(value: string) => {
                  const mode = value === 'latest' || value === 'pinned' ? value : 'latest';
                  setVersionMode(mode);
                  // Reset pinned selection when switching to latest
                  if (mode === 'latest') {
                    setSelectedVersionId('');
                  }
                }}
              >
                <SelectTrigger className="bg-background">
                  <SelectValue />
                </SelectTrigger>
                <SelectContent>
                  <SelectItem value="latest">Latest version</SelectItem>
                  {versions.length > 0 && (
                    <SelectItem value="pinned">Pin to specific version</SelectItem>
                  )}
                </SelectContent>
              </Select>

              {/* Show message when no versions exist */}
              {versionMode === 'latest' && !latestPolicyVersion && (
                <div className="text-sm text-destructive">
                  No published versions available. Publish a version first.
                </div>
              )}

              {/* Show message if agent doesn't have dynamic prompt injection enabled */}
              {selectedAgentVersionId && !isLoadingSelectedAgent && !hasDynamicPromptInjection && (
                <div className="text-sm text-destructive">
                  This agent does not support attaching shared policies. Please contact support.
                </div>
              )}

              {/* Pinned version selector */}
              {versionMode === 'pinned' && versions.length > 0 && (
                <Select value={selectedVersionId} onValueChange={setSelectedVersionId}>
                  <SelectTrigger className="bg-background">
                    <SelectValue placeholder="Select version..." />
                  </SelectTrigger>
                  <SelectContent>
                    {versions.map((version) => (
                      <SelectItem key={version.id} value={version.id}>
                        {version.version != null ? `v${version.version}` : 'Draft'}
                      </SelectItem>
                    ))}
                  </SelectContent>
                </Select>
              )}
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
            {attachMutation.isPending ? 'Attaching...' : 'Attach Agent'}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
};
