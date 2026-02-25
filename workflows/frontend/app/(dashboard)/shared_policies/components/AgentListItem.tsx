'use client';

import Link from 'next/link';
import { ChevronDown, ExternalLink } from 'lucide-react';
import { cn } from '@/lib/utils';
import type { AttachedAgent, SharedPolicyVersion } from '../types';
import { APP_ROUTES } from '@/app/routes';
import { AgentDetailFolders, AgentDetailFiles } from '@/app/(dashboard)/agents/types';

interface ConsolidatedAgent {
  agentName: string;
  isLive: boolean;
  isLiveOutdated: boolean;
  versions: AttachedAgent[];
}

interface AgentListItemProps {
  agentGroup: ConsolidatedAgent;
  isExpanded: boolean;
  latestVersion: SharedPolicyVersion | null | undefined;
  updatingAgentId: string | null;
  onToggleExpand: (agentName: string) => void;
  onUpdateAgent: (agent: AttachedAgent) => void;
  onNavigate?: () => void;
  onDetachAgent?: (agent: AttachedAgent) => void;
}

export const AgentListItem = ({
  agentGroup,
  isExpanded,
  latestVersion,
  updatingAgentId,
  onToggleExpand,
  onUpdateAgent,
  onNavigate,
  onDetachAgent,
}: AgentListItemProps) => {
  return (
    <div className="border border-border/50 rounded-lg overflow-hidden bg-background-secondary/30">
      {/* Agent Header */}
      <div className="w-full px-3 py-2 flex items-center justify-between gap-2 hover:bg-hover transition-colors">
        <button
          type="button"
          onClick={() => onToggleExpand(agentGroup.agentName)}
          className="flex items-center gap-2 flex-1 min-w-0 text-left"
        >
          <ChevronDown
            className={cn(
              'h-4 w-4 text-secondary flex-shrink-0 transition-transform duration-200',
              isExpanded && 'rotate-180',
            )}
          />
          <span className="font-medium text-sm text-primary truncate">{agentGroup.agentName}</span>
        </button>

        {/* Badges */}
        <div className="flex items-center gap-1.5 flex-shrink-0">
          {agentGroup.isLive && (
            <span className="px-2 py-0.5 text-[10px] font-semibold rounded bg-green-500/10 dark:bg-green-500/10 text-green-600 dark:text-green-400 border border-green-500/30 dark:border-green-500/20">
              Live
            </span>
          )}
          {agentGroup.isLiveOutdated && (
            <span className="px-2 py-0.5 text-[10px] font-semibold rounded bg-yellow-500/10 dark:bg-yellow-500/10 text-yellow-600 dark:text-yellow-400 border border-yellow-500/30 dark:border-yellow-500/20">
              Outdated
            </span>
          )}
          <Link
            href={APP_ROUTES.AGENTS.DETAIL.TAB(
              AgentDetailFolders.POLICIES + '_' + AgentDetailFiles.RULES,
              agentGroup.versions[0].agent_id,
            )}
            onClick={(e) => {
              e.stopPropagation();
              onNavigate?.();
            }}
            className="flex-shrink-0 text-secondary hover:text-primary hover:scale-110 transition-all duration-200"
            title="View agent"
          >
            <ExternalLink className="h-3.5 w-3.5" />
          </Link>
        </div>
      </div>

      {/* Expanded Agent Versions */}
      <div
        className={cn(
          'border-t border-border/30 p-0 space-y-0 bg-background-secondary/50 transition-all duration-200',
          isExpanded ? 'max-h-96 opacity-100 overflow-y-auto' : 'max-h-0 opacity-0 overflow-hidden',
        )}
      >
        {isExpanded &&
          agentGroup.versions.map((agent, vIdx) => {
            const isOutdated = !agent.is_using_latest && agent.pinned_version_id !== null;
            const isLast = vIdx === agentGroup.versions.length - 1;

            return (
              <div
                key={agent.agent_id}
                className={cn(
                  'px-3 py-2 transition-colors',
                  isOutdated
                    ? 'bg-yellow-500/5 border-l-2 border-yellow-500/40 hover:bg-yellow-500/10'
                    : 'hover:bg-hover',
                  !isLast && 'border-b border-border/20',
                )}
              >
                <div className="flex items-center justify-between gap-3">
                  {/* Version Info */}
                  <div className="min-w-0 flex-1 space-y-1">
                    {/* Status Badges & Agent Version */}
                    <div className="flex items-center gap-1.5 flex-wrap">
                      {agent.is_live && (
                        <span
                          className={cn(
                            'px-1.5 py-0.5 text-[10px] font-medium rounded',
                            isOutdated
                              ? 'bg-yellow-500/20 text-yellow-300 border border-yellow-500/40'
                              : 'bg-green-500/10 text-green-400 border border-green-500/20',
                          )}
                        >
                          {isOutdated ? 'Live - Outdated' : 'Live'}
                        </span>
                      )}
                      {agent.is_draft && (
                        <span className="px-1.5 py-0.5 text-[10px] font-medium rounded bg-background-secondary/60 text-secondary border border-border">
                          Draft
                        </span>
                      )}
                      <span className="text-[11px] text-secondary">
                        Agent{' '}
                        {agent.agent_version !== null && agent.agent_version !== undefined
                          ? `v${agent.agent_version}`
                          : 'Draft'}
                      </span>
                    </div>

                    {/* Policy Version Info */}
                    <div
                      className={cn(
                        'text-[11px]',
                        isOutdated ? 'text-yellow-600 dark:text-yellow-500' : 'text-secondary',
                      )}
                    >
                      <span>Policy: </span>
                      <span
                        className={cn(
                          'font-medium',
                          agent.is_using_latest
                            ? 'text-green-600 dark:text-green-400'
                            : 'text-yellow-600 dark:text-yellow-400',
                        )}
                      >
                        {agent.pinned_version_number ? `v${agent.pinned_version_number}` : 'Latest'}
                      </span>
                      {agent.is_using_latest && (
                        <span className="ml-1 text-green-600 dark:text-green-400">✓</span>
                      )}
                      {isOutdated && latestVersion && (
                        <span className="ml-2 text-yellow-600 dark:text-yellow-500 font-semibold">
                          (v{latestVersion.version} available)
                        </span>
                      )}
                    </div>
                  </div>

                  {/* Sync Button - always visible when outdated */}
                  {isOutdated && latestVersion && (
                    <button
                      onClick={() => onUpdateAgent(agent)}
                      disabled={updatingAgentId === agent.agent_id}
                      className={cn(
                        'flex-shrink-0 whitespace-nowrap px-2.5 py-1.5 text-[10px] font-semibold rounded',
                        'bg-yellow-500/20 text-yellow-300 border border-yellow-500/40',
                        'hover:bg-yellow-500/30 hover:border-yellow-500/60 transition-colors',
                        'disabled:opacity-50 disabled:cursor-not-allowed',
                      )}
                    >
                      {updatingAgentId === agent.agent_id
                        ? 'Syncing...'
                        : `Sync to v${latestVersion.version}`}
                    </button>
                  )}
                  {/* Detach Button */}
                  <button
                    onClick={() => onDetachAgent?.(agent)}
                    className={cn(
                      'flex-shrink-0 whitespace-nowrap px-2.5 py-1.5 text-[10px] font-semibold rounded',
                      'bg-red-500/10 text-red-400 border border-red-500/30',
                      'hover:bg-red-500/20 hover:border-red-500/40 transition-colors',
                    )}
                  >
                    Detach
                  </button>
                </div>
              </div>
            );
          })}
      </div>
    </div>
  );
};
