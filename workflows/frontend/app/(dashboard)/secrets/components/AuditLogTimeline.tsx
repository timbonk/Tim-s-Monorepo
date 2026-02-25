import { formatDistanceToNow } from 'date-fns';
import { Plus, RefreshCw, XCircle, CheckCircle, Loader2, ScrollText } from 'lucide-react';

import { Badge } from '@/components/ui/badge';

import type { SecretAuditLog } from '../types';

interface AuditLogTimelineProps {
  logs: SecretAuditLog[];
  isLoading: boolean;
}

export function AuditLogTimeline({ logs, isLoading }: AuditLogTimelineProps) {
  const getEventIcon = (eventType: string) => {
    switch (eventType) {
      case 'created':
        return <Plus className="w-3 h-3" />;
      case 'rotated':
        return <RefreshCw className="w-3 h-3" />;
      case 'disabled':
        return <XCircle className="w-3 h-3" />;
      case 'enabled':
        return <CheckCircle className="w-3 h-3" />;
      default:
        return <ScrollText className="w-3 h-3" />;
    }
  };

  const getBadgeStyle = (eventType: string) => {
    switch (eventType) {
      case 'created':
        return 'bg-green-500/20 text-green-300 border-0';
      case 'rotated':
        return 'bg-blue-500/20 text-blue-300 border-0';
      case 'disabled':
        return 'bg-amber-500/20 text-amber-300 border-0';
      case 'enabled':
        return 'bg-emerald-500/20 text-emerald-300 border-0';
      default:
        return 'bg-gray-500/20 text-gray-300 border-0';
    }
  };

  const getDotColor = (eventType: string) => {
    switch (eventType) {
      case 'created':
        return 'bg-green-500';
      case 'rotated':
        return 'bg-blue-500';
      case 'disabled':
        return 'bg-amber-500';
      case 'enabled':
        return 'bg-emerald-500';
      default:
        return 'bg-gray-500';
    }
  };

  const getEventTitle = (eventType: string) => {
    switch (eventType) {
      case 'created':
        return 'Secret created';
      case 'rotated':
        return 'Secret rotated';
      case 'disabled':
        return 'Secret disabled';
      case 'enabled':
        return 'Secret enabled';
      default:
        return eventType;
    }
  };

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
        <p className="text-sm text-muted-foreground">No audit logs yet</p>
      </div>
    );
  }

  return (
    <div className="relative">
      {/* Timeline spine */}
      <div className="absolute left-[120px] top-0 bottom-0 w-px bg-gray-800"></div>

      <div className="space-y-6">
        {logs.map((log) => (
          <div key={log.id} className="relative grid grid-cols-[120px_1fr] gap-6 group">
            {/* Timestamp column */}
            <div className="text-right pr-6">
              <time className="text-sm text-gray-500">
                {formatDistanceToNow(new Date(log.created_at), { addSuffix: true })}
              </time>
            </div>

            {/* Dot on timeline */}
            <div className="absolute left-[120px] top-2 -translate-x-1/2">
              <div
                className={`w-2.5 h-2.5 rounded-full ${getDotColor(log.event_type)} ring-4 ring-[#0a0a0a]`}
              ></div>
            </div>

            {/* Content card */}
            <div className="bg-gray-900/50 rounded-lg p-4 border border-gray-800">
              {/* Header row */}
              <div className="flex items-center justify-between mb-2">
                <Badge
                  className={`inline-flex items-center px-2 py-0.5 text-[11px] font-medium ${getBadgeStyle(log.event_type)}`}
                >
                  <span className="mr-1">{getEventIcon(log.event_type)}</span>
                  <span className="capitalize">{log.event_type}</span>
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

              {/* Title */}
              <h3 className="text-sm font-medium text-white">{getEventTitle(log.event_type)}</h3>

              {/* Metadata */}
              {log.metadata?.ip_address && (
                <p className="text-xs text-gray-500 mt-1">IP: {log.metadata.ip_address}</p>
              )}
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}
