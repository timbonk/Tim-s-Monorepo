'use client';

import { Button } from '@/components/ui/button';
import { Plus, RefreshCw } from 'lucide-react';
import type { SharedPolicyTemplate, SharedPolicyVersion } from '../types';
import { useAgentManagement } from '../hooks/useAgentManagement';
import { AgentBulkUpdateDialog } from './AgentBulkUpdateDialog';
import { AgentListItem } from './AgentListItem';
import { useDetachSharedPolicy } from '../page.state';
import type { AttachedAgent } from '../types';

interface AttachedAgentsListProps {
  template: SharedPolicyTemplate;
  latestVersion?: SharedPolicyVersion | null;
  onAttachClick?: () => void;
  onNavigate?: () => void;
}

export const AttachedAgentsList = ({
  template,
  latestVersion,
  onAttachClick,
  onNavigate,
}: AttachedAgentsListProps) => {
  const {
    showBulkUpdateDialog,
    isUpdating,
    updatingAgentId,
    expandedAgentId,
    outdatedAgents,
    consolidatedAgents,
    setShowBulkUpdateDialog,
    handleBulkUpdate,
    handleUpdateSingleAgent,
    toggleAgentExpansion,
  } = useAgentManagement({ template, latestVersion });

  const detachMutation = useDetachSharedPolicy();

  const handleDetachAgent = async (agent: AttachedAgent) => {
    const agentType = agent.is_draft ? 'Draft' : 'Live';
    const confirmed = window.confirm(
      `Detach "${template.name}" from "${agent.agent_name}" ${agent.agent_version != null ? `v${agent.agent_version}` : 'Draft'} (${agentType})?`,
    );
    if (!confirmed) return;
    try {
      await detachMutation.mutateAsync({
        agent_id: agent.agent_id,
        template_id: template.id,
      });
      // Query invalidation happens in the hook; nothing else required here
    } catch (e) {
      // Toast handled in hook
    }
  };

  return (
    <div className="space-y-3">
      <div className="flex items-center justify-between">
        <h3 className="text-xs font-semibold text-secondary uppercase tracking-wider">
          Attached Agents
        </h3>
        <span className="text-xs text-secondary bg-background-secondary/60 border border-border/30 px-2 py-1 rounded-md">
          {consolidatedAgents.length}
        </span>
      </div>

      {/* Bulk Update Button - show if there are outdated agents */}
      {outdatedAgents.length > 0 && latestVersion && (
        <Button
          variant="outline"
          size="sm"
          className="w-full bg-cyan-500/10 border-cyan-500/20 text-cyan-400 hover:bg-cyan-500/20 hover:border-cyan-500/30 hover:text-cyan-300 transition-colors"
          onClick={() => setShowBulkUpdateDialog(true)}
        >
          <RefreshCw className="mr-2 h-3.5 w-3.5" />
          Sync {outdatedAgents.length} to v{latestVersion.version}
        </Button>
      )}

      {/* Agents List */}
      {consolidatedAgents.length > 0 ? (
        <div className="space-y-2 max-h-96 overflow-y-auto">
          {consolidatedAgents.map((agentGroup) => (
            <AgentListItem
              key={agentGroup.agentName}
              agentGroup={agentGroup}
              isExpanded={expandedAgentId === agentGroup.agentName}
              latestVersion={latestVersion}
              updatingAgentId={updatingAgentId}
              onToggleExpand={toggleAgentExpansion}
              onUpdateAgent={handleUpdateSingleAgent}
              onNavigate={onNavigate}
              onDetachAgent={handleDetachAgent}
            />
          ))}
        </div>
      ) : (
        <div className="p-4 rounded-lg bg-background-secondary/60 border border-border border-dashed text-center">
          <p className="text-sm text-secondary italic">No agents attached yet</p>
          <p className="text-xs text-placeholder mt-1">Click "Attach Agent" to get started</p>
        </div>
      )}

      {/* Attach Agent Button */}
      <Button
        variant="outline"
        size="sm"
        className="w-full bg-blue-500/10 border-blue-500/20 text-blue-400 hover:bg-blue-500/20 hover:border-blue-500/30 hover:text-blue-300 transition-colors"
        onClick={onAttachClick}
      >
        <Plus className="mr-2 h-3.5 w-3.5" />
        Attach Agent
      </Button>

      {/* Bulk Update Dialog */}
      <AgentBulkUpdateDialog
        isOpen={showBulkUpdateDialog}
        onOpenChange={setShowBulkUpdateDialog}
        outdatedAgents={outdatedAgents}
        latestVersion={latestVersion}
        templateName={template.name}
        onConfirm={handleBulkUpdate}
        isUpdating={isUpdating}
      />
    </div>
  );
};
