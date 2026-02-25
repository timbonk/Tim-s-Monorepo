'use client';

import { useState, useMemo } from 'react';
import { X, Pencil } from 'lucide-react';
import { Button } from '@/components/ui/button';
import { Skeleton } from '@/components/ui/skeleton';
import Link from 'next/link';
import type { SharedPolicyTemplate, SharedPolicyVersion } from '../types';
import { useGetVersions } from '../page.state';
import { useTeams } from '@/hooks/useTeams';
import { MetadataEditor } from './MetadataEditor';
import { VersionTimeline } from './VersionTimeline';
import { AttachedAgentsList } from './AttachedAgentsList';
import { getTeamDisplayName } from '../utils';

interface SharedPolicySidebarProps {
  template: SharedPolicyTemplate;
  onClose: () => void;
  onAttachClick?: () => void;
  variant?: 'full' | 'compact'; // full = list view, compact = editor view
  showEditButton?: boolean;
}

export const SharedPolicySidebar = ({
  template,
  onClose,
  onAttachClick,
  variant = 'full',
  showEditButton = true,
}: SharedPolicySidebarProps) => {
  const { data: versionsData, isLoading: isLoadingVersions } = useGetVersions(template.id);
  const { availableTeams } = useTeams();
  const [selectedVersion, setSelectedVersion] = useState<'draft' | string>('draft');

  const versions = useMemo(() => (versionsData || []) as SharedPolicyVersion[], [versionsData]);

  const latestVersion = useMemo(() => versions[0] || null, [versions]);

  const teamDisplay = useMemo(() => {
    return getTeamDisplayName(template.team_id, availableTeams);
  }, [template.team_id, availableTeams]);

  const handleClose = (e: React.MouseEvent) => {
    e.stopPropagation();
    onClose();
  };

  const isCompact = variant === 'compact';

  return (
    <div className="h-full flex flex-col bg-background">
      {/* Header */}
      <div className="bg-background border-b border-border px-6 py-4 flex-shrink-0">
        <div className="flex items-start justify-between gap-3 mb-3">
          <h2 className="text-lg font-semibold text-primary truncate flex-1">{template.name}</h2>
          {!isCompact && (
            <Button
              variant="ghost"
              size="icon"
              onClick={handleClose}
              className="flex-shrink-0 h-8 w-8 hover:bg-hover text-secondary hover:text-primary"
            >
              <X className="h-4 w-4" />
            </Button>
          )}
        </div>

        {/* Team & Type - Inline Display */}
        <div className="flex items-center gap-2 flex-wrap">
          <span className="px-2 py-1 text-xs font-semibold rounded-md inline-flex items-center gap-1 bg-emerald-500/10 text-emerald-400 border border-emerald-500/20">
            <span className="inline-block w-1 h-1 rounded-full bg-emerald-400" />
            {teamDisplay}
          </span>
          <span className="px-2 py-1 text-xs font-semibold rounded-md bg-blue-500/10 text-blue-400 border border-blue-500/20">
            {template.policy_type}
          </span>
        </div>
      </div>

      {/* Content */}
      <div className="flex-1 overflow-y-auto px-6 py-4 space-y-6">
        {/* Metadata Section */}
        <MetadataEditor
          template={template}
          showTeamAndType={false}
          draftRuntimeConditionExpr={template.draft_runtime_condition_expr}
        />

        <div className="h-px bg-border" />

        {/* Version Timeline */}
        {isLoadingVersions ? (
          <div className="space-y-2">
            <Skeleton className="h-8 w-32 bg-skeleton" />
            <Skeleton className="h-20 w-full bg-skeleton" />
          </div>
        ) : (
          <VersionTimeline
            versions={versions}
            selectedVersion={selectedVersion}
            onSelectVersion={setSelectedVersion}
            isLoadingVersions={false}
            showDraft={false}
          />
        )}

        <div className="h-px bg-border" />

        {/* Attached Agents Section */}
        <AttachedAgentsList
          template={template}
          latestVersion={latestVersion}
          onAttachClick={onAttachClick}
          onNavigate={onClose}
        />
      </div>

      {/* Footer */}
      {showEditButton && (
        <div className="border-t border-border bg-background px-6 py-4 flex-shrink-0">
          <Link href={`/shared_policies/${template.id}`} className="block">
            <Button className="w-full h-10 bg-blue-600 hover:bg-blue-700 text-white border-0">
              <Pencil className="mr-2 h-4 w-4" />
              Edit Policy
            </Button>
          </Link>
        </div>
      )}
    </div>
  );
};
