'use client';

import { useState } from 'react';
import { cn } from '@/lib/utils';
import { ChevronDown, CheckIcon, X } from 'lucide-react';
import { timeAgo } from '@/app/(dashboard)/utils';
import { Input } from '@/components/ui/input';
import { Textarea } from '@/components/ui/textarea';
import { BodySmall } from '@/components/typography/brand';
import { StatusCell } from '@/app/(dashboard)/knowledge/shared/table-cells/status-cell';
import { TicketStatus } from '@/app/(dashboard)/tickets/types';
import { isSnakeCase } from '@/lib/strings/isSnakeCase';
import type { LLMAction, LLMActionTemplate, LLMActionVersion } from '../../types';

interface ActionsSidebarProps {
  template: LLMActionTemplate;
  versions: LLMActionVersion[] | null;
  selectedVersion: 'draft' | string;
  onSelectVersion: (versionId: 'draft' | string) => void;
  selectedAction: LLMAction | null;
  setSelectedAction: React.Dispatch<React.SetStateAction<LLMAction | null>>;
}

export const ActionsSidebar = ({
  template,
  versions,
  selectedVersion,
  onSelectVersion,
  selectedAction,
  setSelectedAction,
}: ActionsSidebarProps) => {
  const [isExpanded, setIsExpanded] = useState(false);

  const status = template.versions_count > 0 ? 'LIVE' : 'DRAFT';
  const sortedVersions = versions
    ? [...versions]
        .filter((v) => v.version !== null)
        .sort((a, b) => (b.version ?? 0) - (a.version ?? 0))
    : [];
  const totalCount = 1 + sortedVersions.length; // draft + published

  const handleNameChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    setSelectedAction((prev) => (prev ? { ...prev, name: e.target.value } : prev));
  };

  const handleDescriptionChange = (e: React.ChangeEvent<HTMLTextAreaElement>) => {
    setSelectedAction((prev) => (prev ? { ...prev, description: e.target.value } : prev));
  };

  return (
    <div className="w-[320px] border-r border-border overflow-y-auto bg-background flex-shrink-0">
      <div className="px-6 py-4 space-y-6">
        {/* Metadata */}
        <div className="space-y-3">
          <div className="flex items-center justify-between">
            <span className="text-xs font-semibold text-secondary uppercase tracking-wider">
              Metadata
            </span>
            <StatusCell
              status={status as TicketStatus}
              className="h-6 min-w-[54px] justify-center text-[10px]"
            />
          </div>

          <div className="space-y-1">
            <label className="text-xs font-medium text-secondary">Name</label>
            <div className="flex items-center gap-2">
              <Input
                value={selectedAction?.name || ''}
                onChange={handleNameChange}
                placeholder="api_name"
                className="h-8 text-sm"
              />
              {selectedAction?.name && (
                <span className="flex-shrink-0">
                  {isSnakeCase(selectedAction.name) ? (
                    <BodySmall className="flex items-center gap-1 text-green-500">
                      <CheckIcon className="w-3 h-3" />
                    </BodySmall>
                  ) : (
                    <BodySmall className="flex items-center gap-1 text-red-500">
                      <X className="w-3 h-3" />
                    </BodySmall>
                  )}
                </span>
              )}
            </div>
          </div>

          <div className="space-y-1">
            <label className="text-xs font-medium text-secondary">Description</label>
            <Textarea
              value={selectedAction?.description || ''}
              onChange={handleDescriptionChange}
              placeholder="What does this API do?"
              className="text-sm resize-none min-h-[60px]"
              rows={2}
            />
          </div>
        </div>

        <div className="h-px bg-border" />

        {/* Version Timeline */}
        <div className="space-y-2">
          <button
            onClick={() => setIsExpanded(!isExpanded)}
            className="w-full flex items-center justify-between gap-2 group"
          >
            <div className="flex items-center gap-2">
              <ChevronDown
                className={cn(
                  'h-3.5 w-3.5 text-secondary transition-transform duration-200 group-hover:text-primary',
                  isExpanded && 'rotate-180',
                )}
              />
              <h3 className="text-xs font-semibold text-secondary uppercase tracking-wider group-hover:text-primary transition-colors">
                Versions
              </h3>
            </div>
            <span className="text-xs text-secondary bg-background-secondary/60 border border-border/30 px-2 py-1 rounded-md">
              {totalCount}
            </span>
          </button>

          {isExpanded && (
            <div className="relative">
              {/* Timeline line */}
              <div className="absolute left-[5px] top-2 bottom-0 w-[2px] bg-gradient-to-b from-border via-border to-border" />

              <div className="space-y-4 relative z-10">
                {/* Draft Checkpoint */}
                <div className="flex gap-3 items-start pb-4">
                  <button
                    onClick={() => onSelectVersion('draft')}
                    className="relative flex flex-col items-center flex-shrink-0 pt-0.5"
                  >
                    <div
                      className={cn(
                        'w-3 h-3 rounded-full border-2 transition-all z-20 bg-background-secondary shadow-sm cursor-pointer',
                        selectedVersion === 'draft'
                          ? 'bg-blue-500 border-blue-400 shadow-md shadow-blue-500/50'
                          : 'border-border hover:border-primary',
                      )}
                    />
                  </button>
                  <button
                    onClick={() => onSelectVersion('draft')}
                    className={cn(
                      'flex-1 min-w-0 pt-0.5 text-left transition-colors',
                      selectedVersion === 'draft'
                        ? 'text-blue-500 dark:text-blue-300'
                        : 'text-secondary hover:text-primary',
                    )}
                  >
                    <div className="flex items-center justify-between gap-2">
                      <span className="font-semibold text-xs">Draft</span>
                      <span className="text-[9px] text-secondary flex-shrink-0">Working</span>
                    </div>
                  </button>
                </div>

                {/* Published Versions */}
                {sortedVersions.map((v, idx) => {
                  const ms =
                    typeof v.created_at === 'string' ? Date.parse(v.created_at) : v.created_at;
                  const isSelected = selectedVersion === v.id;

                  return (
                    <div key={v.id} className="flex gap-3 items-start">
                      <button
                        onClick={() => onSelectVersion(v.id)}
                        className="relative flex flex-col items-center flex-shrink-0 pt-0.5"
                      >
                        <div
                          className={cn(
                            'w-3 h-3 rounded-full border-2 transition-all z-20 bg-background-secondary shadow-sm cursor-pointer',
                            isSelected
                              ? 'bg-blue-500 border-blue-400 shadow-md shadow-blue-500/50'
                              : 'border-border hover:border-primary',
                          )}
                        />
                      </button>
                      <button
                        onClick={() => onSelectVersion(v.id)}
                        className={cn(
                          'flex-1 min-w-0 pt-0.5 text-left transition-colors',
                          isSelected
                            ? 'text-blue-500 dark:text-blue-300'
                            : 'text-secondary hover:text-primary',
                        )}
                      >
                        <div className="flex items-center justify-between gap-2">
                          <div className="flex items-center gap-1.5">
                            <span className="font-semibold text-xs">v{v.version}</span>
                            {idx === 0 && (
                              <span className="text-green-600 dark:text-green-400 text-[8px] font-semibold px-1 py-0.5 rounded bg-green-500/10 dark:bg-green-500/10 border border-green-500/30 dark:border-green-500/20">
                                LATEST
                              </span>
                            )}
                          </div>
                          <span className="text-[9px] text-secondary whitespace-nowrap flex-shrink-0">
                            {ms ? timeAgo(ms) : '—'}
                          </span>
                        </div>
                      </button>
                    </div>
                  );
                })}
              </div>

              {sortedVersions.length === 0 && (
                <p className="text-[11px] text-secondary italic pl-4 py-2">
                  No published versions yet
                </p>
              )}
            </div>
          )}
        </div>
      </div>
    </div>
  );
};
