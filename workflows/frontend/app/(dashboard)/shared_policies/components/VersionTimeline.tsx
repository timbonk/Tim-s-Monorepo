'use client';

import { useState } from 'react';
import { Badge } from '@/components/ui/badge';
import { Skeleton } from '@/components/ui/skeleton';
import type { SharedPolicyVersion } from '../types';
import { timeAgo } from '@/app/(dashboard)/utils';
import { cn } from '@/lib/utils';
import { ChevronDown } from 'lucide-react';
import { parseBoldMarkdown } from '../utils';

interface VersionTimelineProps {
  versions: SharedPolicyVersion[];
  selectedVersion?: 'draft' | string;
  onSelectVersion?: (versionId: 'draft' | string) => void;
  isLoadingVersions?: boolean;
  isComputingVersion?: string | null;
  hasUnsavedDraftChanges?: boolean;
  showDraft?: boolean;
}

export const VersionTimeline = ({
  versions,
  selectedVersion,
  onSelectVersion,
  isLoadingVersions,
  isComputingVersion,
  hasUnsavedDraftChanges,
  showDraft = true,
}: VersionTimelineProps) => {
  const [isExpanded, setIsExpanded] = useState(false);

  return (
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
          {(showDraft ? 1 : 0) + versions.length}
        </span>
      </button>

      {isExpanded && (
        <>
          {isLoadingVersions ? (
            <div className="space-y-2">
              <Skeleton className="h-8 w-full rounded-md bg-skeleton" />
              <Skeleton className="h-8 w-full rounded-md bg-skeleton" />
              <Skeleton className="h-8 w-full rounded-md bg-skeleton" />
            </div>
          ) : (
            <div className="relative">
              {/* Continuous timeline line - runs through all items */}
              <div className="absolute left-[5px] top-2 bottom-0 w-[2px] bg-gradient-to-b from-border via-border to-border" />

              {/* All timeline items */}
              <div className="space-y-4 relative z-10">
                {/* Draft Checkpoint */}
                {showDraft && (
                  <div className="flex gap-3 items-start pb-4">
                    <button
                      onClick={() => onSelectVersion?.('draft')}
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
                      onClick={() => onSelectVersion?.('draft')}
                      className={cn(
                        'w-full text-left transition-colors flex-1 min-w-0 pt-0.5',
                        selectedVersion === 'draft'
                          ? 'text-blue-500 dark:text-blue-300'
                          : 'text-secondary hover:text-primary',
                      )}
                    >
                      <div className="flex items-center justify-between gap-2">
                        <div className="flex items-center gap-1.5">
                          <span className="font-semibold text-xs">Draft</span>
                          {hasUnsavedDraftChanges && (
                            <span className="px-1.5 py-0.5 text-[10px] font-semibold rounded bg-yellow-500/20 dark:bg-yellow-500/20 text-yellow-600 dark:text-yellow-400 border border-yellow-500/40">
                              Unsaved
                            </span>
                          )}
                        </div>
                        <span className="text-[9px] text-secondary flex-shrink-0">Working</span>
                      </div>
                    </button>
                  </div>
                )}

                {/* Published Versions */}
                {versions.map((v, idx) => {
                  const hasError = v.computed?.status === 'failed';
                  const isComputing = isComputingVersion === v.id;
                  const ms =
                    typeof v.created_at === 'string' ? Date.parse(v.created_at) : v.created_at;
                  const hasSummary = v.computed?.scenario_section?.summary;

                  return (
                    <div key={v.id} className="flex gap-3 items-start">
                      {/* Checkpoint Dot */}
                      <button
                        onClick={() => onSelectVersion?.(v.id)}
                        className="relative flex flex-col items-center flex-shrink-0 pt-0.5"
                      >
                        <div
                          className={cn(
                            'w-3 h-3 rounded-full border-2 transition-all z-20 bg-background-secondary shadow-sm cursor-pointer',
                            selectedVersion === v.id
                              ? 'bg-blue-500 border-blue-400 shadow-md shadow-blue-500/50'
                              : hasError
                                ? 'bg-red-500/40 border-red-500 shadow-red-500/30'
                                : 'border-border hover:border-primary',
                          )}
                        />
                      </button>

                      {/* Version Content */}
                      <div className="flex-1 min-w-0 pt-0.5">
                        <button
                          onClick={() => onSelectVersion?.(v.id)}
                          className={cn(
                            'w-full text-left transition-colors',
                            selectedVersion === v.id
                              ? 'text-blue-500 dark:text-blue-300'
                              : 'text-secondary hover:text-primary',
                          )}
                        >
                          {/* Version Header */}
                          <div className="flex items-center justify-between gap-2 mb-1">
                            <div className="flex items-center gap-1.5 flex-wrap">
                              <span className="font-semibold text-xs">v{v.version}</span>
                              {idx === 0 && (
                                <span className="text-green-600 dark:text-green-400 text-[8px] font-semibold px-1 py-0.5 rounded bg-green-500/10 dark:bg-green-500/10 border border-green-500/30 dark:border-green-500/20">
                                  LATEST
                                </span>
                              )}
                              {hasError && (
                                <span className="text-red-600 dark:text-red-400 text-[8px] font-semibold px-1 py-0.5 rounded bg-red-500/10 dark:bg-red-500/10 border border-red-500/30 dark:border-red-500/20">
                                  FAILED
                                </span>
                              )}
                              {isComputing && (
                                <span className="text-cyan-600 dark:text-cyan-400 text-[8px] font-semibold px-1 py-0.5 rounded bg-cyan-500/10 dark:bg-cyan-500/10 border border-cyan-500/30 dark:border-cyan-500/20">
                                  COMPUTING
                                </span>
                              )}
                            </div>
                            <span className="text-[9px] text-secondary whitespace-nowrap flex-shrink-0">
                              {ms ? timeAgo(ms) : '—'}
                            </span>
                          </div>

                          {/* Summary - always shown */}
                          {hasSummary && v.computed?.scenario_section?.summary && (
                            <p className="text-xs text-secondary leading-relaxed mt-2 p-3 rounded-lg bg-background-secondary/60 border border-border/50 hover:border-border/70 transition-colors">
                              {parseBoldMarkdown(v.computed.scenario_section.summary)}
                            </p>
                          )}
                        </button>
                      </div>
                    </div>
                  );
                })}
              </div>

              {versions.length === 0 && (
                <p className="text-[11px] text-secondary italic pl-4 py-2">
                  No published versions yet
                </p>
              )}
            </div>
          )}
        </>
      )}
    </div>
  );
};
