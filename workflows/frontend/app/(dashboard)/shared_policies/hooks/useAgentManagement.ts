import { useState, useCallback, useMemo } from 'react';
import { toast } from 'sonner';
import type { SharedPolicyTemplate, SharedPolicyVersion, AttachedAgent } from '../types';
import { useBulkUpdateAgentsToLatestVersion } from './useSharedPolicyMutations';
import { getOutdatedAgents, consolidateAgentVersions } from '../utils';

interface UseAgentManagementParams {
  template: SharedPolicyTemplate;
  latestVersion?: SharedPolicyVersion | null;
}

export const useAgentManagement = ({ template, latestVersion }: UseAgentManagementParams) => {
  const [showBulkUpdateDialog, setShowBulkUpdateDialog] = useState(false);
  const [isUpdating, setIsUpdating] = useState(false);
  const [updatingAgentId, setUpdatingAgentId] = useState<string | null>(null);
  const [expandedAgentId, setExpandedAgentId] = useState<string | null>(null);
  const { bulkUpdate } = useBulkUpdateAgentsToLatestVersion();

  // Count outdated agents (pinned to old version)
  const outdatedAgents = getOutdatedAgents(template.attached_agents);

  // Consolidate all versions of the same agent by agent_name
  const consolidatedAgents = useMemo(() => {
    const agents = template.attached_agents || [];
    const consolidated = consolidateAgentVersions(agents);

    return consolidated.map(({ agentName, versions }) => {
      // Find the live version if it exists
      const liveVersion = versions.find((v) => v.is_live);
      const isLiveOutdated = liveVersion
        ? !liveVersion.is_using_latest && liveVersion.pinned_version_id !== null
        : false;

      return {
        agentName,
        isLive: !!liveVersion,
        isLiveOutdated,
        versions,
      };
    });
  }, [template.attached_agents]);

  // Bulk update all outdated agents
  const handleBulkUpdate = useCallback(async () => {
    if (!latestVersion || outdatedAgents.length === 0 || isUpdating) return;

    setIsUpdating(true);
    try {
      await bulkUpdate(template.id, outdatedAgents, latestVersion.id);
      setShowBulkUpdateDialog(false);
    } catch (error) {
      console.error('Bulk update error:', error);
      const message = error instanceof Error ? error.message : 'Failed to update agents';
      toast.error(message);
    } finally {
      setIsUpdating(false);
    }
  }, [bulkUpdate, latestVersion, template, outdatedAgents, isUpdating]);

  // Update a single agent
  const handleUpdateSingleAgent = useCallback(
    async (agent: AttachedAgent) => {
      if (!latestVersion || updatingAgentId) return;

      setUpdatingAgentId(agent.agent_id);
      try {
        await bulkUpdate(template.id, [agent], latestVersion.id);
      } catch (error) {
        console.error('Update agent error:', error);
        const message = error instanceof Error ? error.message : 'Failed to update agent';
        toast.error(message);
      } finally {
        setUpdatingAgentId(null);
      }
    },
    [bulkUpdate, latestVersion, template, updatingAgentId],
  );

  // Toggle agent expansion
  const toggleAgentExpansion = useCallback((agentName: string) => {
    setExpandedAgentId((prev) => (prev === agentName ? null : agentName));
  }, []);

  return {
    // State
    showBulkUpdateDialog,
    isUpdating,
    updatingAgentId,
    expandedAgentId,
    // Computed values
    outdatedAgents,
    consolidatedAgents,
    // Handlers
    setShowBulkUpdateDialog,
    handleBulkUpdate,
    handleUpdateSingleAgent,
    toggleAgentExpansion,
  };
};
