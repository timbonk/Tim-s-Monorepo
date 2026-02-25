'use client';

import { RefreshCw } from 'lucide-react';
import { Button } from '@/components/ui/button';
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from '@/components/ui/dialog';
import type { SharedPolicyVersion, AttachedAgent } from '../types';

interface AgentBulkUpdateDialogProps {
  isOpen: boolean;
  onOpenChange: (open: boolean) => void;
  outdatedAgents: AttachedAgent[];
  latestVersion: SharedPolicyVersion | null | undefined;
  templateName: string;
  onConfirm: () => void;
  isUpdating: boolean;
}

export const AgentBulkUpdateDialog = ({
  isOpen,
  onOpenChange,
  outdatedAgents,
  latestVersion,
  templateName,
  onConfirm,
  isUpdating,
}: AgentBulkUpdateDialogProps) => {
  // Group outdated agents by agent name for display
  const groupedAgents = Array.from(
    outdatedAgents.reduce((map, agent) => {
      const existing = map.get(agent.agent_name);
      if (existing) {
        existing.push(agent);
      } else {
        map.set(agent.agent_name, [agent]);
      }
      return map;
    }, new Map<string, AttachedAgent[]>()),
  );

  return (
    <Dialog open={isOpen} onOpenChange={onOpenChange}>
      <DialogContent className="max-w-lg">
        <DialogHeader>
          <DialogTitle>Update Agents to Latest Version</DialogTitle>
          <DialogDescription>
            This will update {outdatedAgents.length} agent
            {outdatedAgents.length > 1 ? 's' : ''} to use version{' '}
            {latestVersion?.version ?? 'latest'} of "{templateName}".
          </DialogDescription>
        </DialogHeader>
        <div className="py-4 space-y-4">
          <div>
            <p className="text-xs font-semibold text-secondary uppercase tracking-wider mb-3">
              Agents to be updated ({outdatedAgents.length})
            </p>
            <div className="max-h-56 overflow-y-auto space-y-2 border border-border rounded-lg p-3 bg-background-secondary/30">
              {groupedAgents.map(([agentName, agentVersions]) => (
                <div
                  key={agentName}
                  className="border border-border/50 rounded-lg overflow-hidden bg-background-secondary/20 hover:border-border/70 transition-colors"
                >
                  {/* Agent Template Header */}
                  <div className="px-3 py-2.5 bg-background-secondary/30 border-b border-border/50">
                    <div className="flex items-center justify-between gap-2">
                      <span className="font-semibold text-sm text-primary">{agentName}</span>
                      <span className="text-[10px] text-secondary bg-background-secondary/60 border border-border/30 px-2 py-0.5 rounded">
                        {agentVersions.length} version
                        {agentVersions.length > 1 ? 's' : ''}
                      </span>
                    </div>
                  </div>

                  {/* Agent Versions List */}
                  <div className="divide-y divide-border/30">
                    {agentVersions.map((agent) => (
                      <div
                        key={agent.agent_id}
                        className="px-3 py-2 hover:bg-hover transition-colors"
                      >
                        <div className="flex items-center justify-between gap-2 mb-1.5">
                          <div className="flex items-center gap-1.5">
                            <span className="text-[11px] text-secondary">
                              Agent v{agent.agent_version}
                            </span>
                            {agent.is_live && (
                              <span className="px-1.5 py-0.5 text-[9px] font-semibold rounded bg-green-500/10 dark:bg-green-500/10 text-green-600 dark:text-green-400 border border-green-500/30 dark:border-green-500/20">
                                Live
                              </span>
                            )}
                          </div>
                        </div>
                        <div className="flex items-center gap-1.5 text-[10px] text-secondary">
                          <span>
                            Policy:{' '}
                            {agent.pinned_version_number != null
                              ? `v${agent.pinned_version_number}`
                              : 'Latest'}
                          </span>
                          <span className="text-placeholder">→</span>
                          <span className="font-medium text-cyan-600 dark:text-cyan-400">
                            {latestVersion?.version != null
                              ? `v${latestVersion.version}`
                              : 'Latest'}
                          </span>
                        </div>
                      </div>
                    ))}
                  </div>
                </div>
              ))}
            </div>
          </div>
          <div className="p-3 rounded-lg bg-blue-500/5 border border-blue-500/20">
            <p className="text-xs text-secondary leading-relaxed">
              These agents will immediately start using the latest version. You can manually revert
              them to older versions if needed.
            </p>
          </div>
        </div>
        <DialogFooter>
          <Button variant="outline" onClick={() => onOpenChange(false)} disabled={isUpdating}>
            Cancel
          </Button>
          <Button onClick={onConfirm} disabled={isUpdating}>
            {isUpdating ? (
              <>
                <RefreshCw className="mr-2 h-4 w-4 animate-spin" />
                Updating...
              </>
            ) : (
              <>
                <RefreshCw className="mr-2 h-4 w-4" />
                Update All
              </>
            )}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
};
