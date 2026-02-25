'use client';

import { KBDocumentAuditLog } from '../../../../types';
import { formatDistanceToNow } from 'date-fns';
import { Loader2, Pencil, ScrollText, Trash2, Undo2 } from 'lucide-react';

import { Badge } from '@/components/ui/badge';

interface DocumentVersionTimelineProps {
  logs: KBDocumentAuditLog[];
  isLoading: boolean;
}

const getChangedFields = (log: KBDocumentAuditLog): string[] => {
  const candidate = log.metadata?.changed_fields;
  if (!Array.isArray(candidate)) return [];
  return candidate.filter((value): value is string => typeof value === 'string');
};

const getEventIcon = (eventType: string) => {
  switch (eventType) {
    case 'edit':
      return <Pencil className="w-3 h-3" />;
    case 'delete':
      return <Trash2 className="w-3 h-3" />;
    case 'restore':
      return <Undo2 className="w-3 h-3" />;
    default:
      return <ScrollText className="w-3 h-3" />;
  }
};

const getEventLabel = (eventType: string) => {
  switch (eventType) {
    case 'edit':
      return 'Edited';
    case 'delete':
      return 'Deleted';
    case 'restore':
      return 'Restored';
    default:
      return eventType;
  }
};

const getBadgeStyle = (eventType: string) => {
  switch (eventType) {
    case 'edit':
      return 'bg-blue-500/20 text-blue-300 border-0';
    case 'delete':
      return 'bg-red-500/20 text-red-300 border-0';
    case 'restore':
      return 'bg-emerald-500/20 text-emerald-300 border-0';
    default:
      return 'bg-gray-500/20 text-gray-300 border-0';
  }
};

const getDotColor = (eventType: string) => {
  switch (eventType) {
    case 'edit':
      return 'bg-blue-500';
    case 'delete':
      return 'bg-red-500';
    case 'restore':
      return 'bg-emerald-500';
    default:
      return 'bg-gray-500';
  }
};

export const DocumentVersionTimeline = ({ logs, isLoading }: DocumentVersionTimelineProps) => {
  if (isLoading) {
    return (
      <div className="flex justify-center items-center py-12">
        <Loader2 className="h-8 w-8 animate-spin text-muted-foreground" />
      </div>
    );
  }

  if (logs.length === 0) {
    return (
      <div className="flex flex-col items-center justify-center py-12 text-center">
        <ScrollText className="h-12 w-12 text-muted-foreground mb-4" />
        <p className="text-sm text-muted-foreground">No version history yet</p>
      </div>
    );
  }

  return (
    <div className="relative">
      <div className="absolute left-[120px] top-0 bottom-0 w-px bg-gray-800"></div>

      <div className="space-y-6">
        {logs.map((log) => {
          const changedFields = getChangedFields(log);
          return (
            <div key={log.id} className="relative grid grid-cols-[120px_1fr] gap-6">
              <div className="text-right pr-6">
                <time className="text-sm text-gray-500">
                  {formatDistanceToNow(new Date(log.created_at), { addSuffix: true })}
                </time>
              </div>

              <div className="absolute left-[120px] top-2 -translate-x-1/2">
                <div
                  className={`w-2.5 h-2.5 rounded-full ${getDotColor(log.event_type)} ring-4 ring-[#0a0a0a]`}
                ></div>
              </div>

              <div className="bg-gray-900/50 rounded-lg p-4 border border-gray-800">
                <div className="flex items-center justify-between mb-2">
                  <Badge
                    className={`inline-flex items-center px-2 py-0.5 text-[11px] font-medium ${getBadgeStyle(log.event_type)}`}
                  >
                    <span className="mr-1">{getEventIcon(log.event_type)}</span>
                    <span>{getEventLabel(log.event_type)}</span>
                  </Badge>

                  <div className="flex items-center gap-2">
                    <div className="w-5 h-5 rounded-full bg-gray-800 flex items-center justify-center text-[10px] font-medium text-gray-400">
                      {log.performed_by_name?.charAt(0).toUpperCase() || '?'}
                    </div>
                    <span className="text-xs text-gray-500">
                      {log.performed_by_name || 'Unknown'}
                    </span>
                  </div>
                </div>

                {changedFields.length > 0 && (
                  <p className="text-xs text-gray-500">Changed: {changedFields.join(', ')}</p>
                )}
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
};
