'use client';

import { useEffect } from 'react';
import { ScrollArea } from '@/components/ui/scroll-area';
import { Button } from '@/components/ui/button';
import { cn } from '@/lib/utils';
import { X, Clock, User, History } from 'lucide-react';
import type { SharedCodeVersion } from '../../types';
import { sortVersionsDraftFirst } from '@/lib/versions/compareVersions';
import { formatDate } from '@/lib/formatters/formatDate';

interface VersionHistoryProps {
  versions: SharedCodeVersion[];
  selectedVersionId: string;
  onVersionSelect: (versionId: string) => void;
  onClose: () => void;
}

const VersionHistory = ({
  versions,
  selectedVersionId,
  onVersionSelect,
  onClose,
}: VersionHistoryProps) => {
  const sortedVersions = sortVersionsDraftFirst(versions);

  // Find the index of the first committed (non-draft) version for "Latest" badge
  const firstCommittedIndex = sortedVersions.findIndex((v) => !v.is_draft);

  // Keyboard navigation
  useEffect(() => {
    const handleKeyDown = (e: KeyboardEvent) => {
      // Escape always works
      if (e.key === 'Escape') {
        onClose();
        return;
      }

      // Ignore arrow keys when focused on input/editor
      const activeEl = document.activeElement;
      const isEditing =
        activeEl?.tagName === 'INPUT' ||
        activeEl?.tagName === 'TEXTAREA' ||
        activeEl?.getAttribute('contenteditable') === 'true' ||
        activeEl?.closest('.cm-editor');

      if (isEditing) return;

      const currentIndex = sortedVersions.findIndex((v) => v.id === selectedVersionId);
      if (currentIndex === -1) return;

      if (e.key === 'ArrowUp' && currentIndex > 0) {
        e.preventDefault();
        onVersionSelect(sortedVersions[currentIndex - 1].id);
      } else if (e.key === 'ArrowDown' && currentIndex < sortedVersions.length - 1) {
        e.preventDefault();
        onVersionSelect(sortedVersions[currentIndex + 1].id);
      }
    };

    window.addEventListener('keydown', handleKeyDown);
    return () => window.removeEventListener('keydown', handleKeyDown);
  }, [sortedVersions, selectedVersionId, onVersionSelect, onClose]);

  return (
    <div className="h-full flex flex-col">
      {/* Header */}
      <div className="px-4 py-3 border-b flex items-center justify-between">
        <div className="flex items-center gap-2">
          <History className="h-4 w-4 text-muted-foreground" />
          <span className="font-medium text-sm">Version History</span>
        </div>
        <Button variant="ghost" size="icon" className="h-7 w-7" onClick={onClose}>
          <X className="h-4 w-4" />
        </Button>
      </div>

      {/* Version List */}
      <ScrollArea className="flex-1">
        <div>
          {sortedVersions.map((version, index) => {
            const isSelected = version.id === selectedVersionId;
            const isLatest = index === firstCommittedIndex;

            return (
              <div
                key={version.id}
                onClick={() => onVersionSelect(version.id)}
                className={cn(
                  'flex flex-col p-3 border-b cursor-pointer transition-colors duration-150',
                  isSelected ? 'bg-blue-500/10' : 'hover:bg-background-secondary',
                )}
              >
                <div className="flex items-center justify-between w-full">
                  <div className="flex items-center gap-2">
                    <span className="font-medium text-sm text-primary">
                      {version.is_draft ? 'Draft' : `v${version.version}`}
                    </span>
                    {!version.is_draft && isLatest && (
                      <span className="text-[10px] px-1.5 py-0.5 rounded-full bg-primary/20 text-primary">
                        Latest
                      </span>
                    )}
                    {version.is_draft ? (
                      <span className="text-[10px] px-1.5 py-0.5 rounded-full bg-amber-500/20 text-amber-400">
                        Unpublished
                      </span>
                    ) : (
                      <span className="text-[10px] px-1.5 py-0.5 rounded-full bg-green-500/20 text-green-400">
                        Published
                      </span>
                    )}
                    {isSelected && (
                      <span className="text-[10px] px-1.5 py-0.5 rounded-full bg-blue-500/20 text-blue-400">
                        Selected
                      </span>
                    )}
                  </div>
                </div>

                {version.commit_message && (
                  <p className="text-xs text-muted-foreground mt-1.5 line-clamp-2 italic">
                    {version.commit_message}
                  </p>
                )}

                <div className="flex items-center gap-2 text-[11px] text-muted-foreground mt-2">
                  <div className="flex items-center gap-1">
                    <User className="h-3 w-3" />
                    <span className="truncate max-w-[100px]">
                      {version.created_by_name || 'Unknown'}
                    </span>
                  </div>
                  <span>·</span>
                  <div className="flex items-center gap-1">
                    <Clock className="h-3 w-3" />
                    <span>{formatDate(version.created_at)}</span>
                  </div>
                </div>
              </div>
            );
          })}
        </div>
      </ScrollArea>
    </div>
  );
};

export default VersionHistory;
