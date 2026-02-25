import { HistoryTicket, TicketMedium } from '@/app/(dashboard)/tickets/types';
import { ScrollArea } from '@/components/ui/scroll-area';
import { StatusCell } from '@/app/(dashboard)/knowledge/shared/table-cells/status-cell';
import { Heading6 } from '@/components/typography/brand';
import { formatDate } from '@/lib/formatters/formatDate';
import { formatDuration } from '@/app/(dashboard)/utils';
import { Phone, CircleDot } from 'lucide-react';
import { ResolutionStatus } from '@/app/(dashboard)/tickets/types';
import { pluralize } from '@/app/(dashboard)/agents/utils';
import { ResolutionStatusBadge } from '@/components/chips/ResolutionChip';

interface VoiceTicketHistoryProps {
  tickets: HistoryTicket[];
  isLoading: boolean;
  height: number | string;
  currentCallId?: string | null;
  onSelect: (callId: string) => void;
}

export const VoiceTicketHistory = ({
  tickets,
  isLoading,
  height,
  currentCallId,
  onSelect,
}: VoiceTicketHistoryProps) => {
  return (
    <div className="flex flex-col h-full">
      {/* Header */}
      <div className="px-4 pb-3 border-b border-border">
        <Heading6>User's journey</Heading6>
        <p className="text-xs text-secondary mt-0.5">
          {tickets.length} {pluralize(tickets.length, 'call')}
        </p>
      </div>

      {/* Content */}
      <ScrollArea
        className="px-4"
        style={{ height: typeof height === 'string' ? height : `${height}px` }}
      >
        {isLoading ? (
          <div className="flex items-center justify-center py-8">
            <p className="text-sm text-secondary">Loading history…</p>
          </div>
        ) : tickets.length === 0 ? (
          <div className="flex flex-col items-center justify-center py-8 text-center">
            <Phone className="h-8 w-8 text-secondary opacity-50 mb-2" />
            <p className="text-sm text-secondary">No previous calls found</p>
            <p className="text-xs text-secondary mt-1">This is the first interaction</p>
          </div>
        ) : (
          <div className="pt-3 pb-8 space-y-2">
            {/* Timeline line */}
            <div className="relative">
              <div className="absolute left-[18px] top-3 bottom-3 w-[2px] bg-border" />

              {tickets.map((ht, index) => {
                const isCurrent = currentCallId && ht.call_id === currentCallId;
                return (
                  <button
                    key={ht.call_id}
                    onClick={() => onSelect(ht.call_id)}
                    className="relative w-full text-left group"
                  >
                    <div className="flex gap-3">
                      {/* Timeline dot with number or icon */}
                      <div className="relative z-10 mt-1">
                        <div
                          className={
                            'h-9 w-9 rounded-full flex items-center justify-center transition-all ' +
                            (isCurrent
                              ? 'bg-primary border-primary'
                              : 'bg-background border-2 border-border group-hover:border-primary/50')
                          }
                        >
                          {isCurrent ? (
                            <CircleDot className="h-4 w-4 text-primary-foreground animate-pulse" />
                          ) : (
                            <span className="text-sm font-semibold text-secondary group-hover:text-primary transition-colors">
                              {index + 1}
                            </span>
                          )}
                        </div>
                      </div>

                      {/* Content */}
                      <div
                        className={`flex-1 border rounded-lg p-3 transition-all ${isCurrent ? 'bg-primary/5 border-primary shadow-sm' : 'bg-card border-border hover:bg-accent/50 hover:border-accent group-hover:shadow-sm'}`}
                      >
                        {/* Date and Status */}
                        <div className="flex items-center justify-between gap-2 mb-1.5">
                          <div className="flex items-center gap-2">
                            <time className="text-xs text-foreground">
                              {formatDate(ht.created_at)}
                            </time>
                            {isCurrent && (
                              <span className="text-[10px] font-medium px-1.5 py-0.5 rounded border border-primary/40 text-primary bg-primary/10">
                                Current
                              </span>
                            )}
                          </div>
                          <StatusCell status={ht.status} />
                        </div>

                        {/* Summary */}
                        <p className="text-sm text-secondary line-clamp-2 mb-2">
                          {ht.summary || ht.reason || 'No summary available'}
                        </p>

                        {/* Footer with Resolution Status and Duration */}
                        <div className="flex items-center justify-between">
                          <ResolutionStatusBadge
                            isBold={false}
                            ticketMedium={TicketMedium.VOICE}
                            session_analysis={{
                              sentiment_reasoning: [],
                              summary: '',
                              sentiment: '',
                              tags: [],
                              resolution_reasoning: [],
                              resolution_status: ht.resolution_status as ResolutionStatus,
                              transfer_summary: '',
                            }}
                          />
                          {ht.duration_seconds && (
                            <span className="text-xs text-secondary">
                              {formatDuration(ht.duration_seconds)}
                            </span>
                          )}
                        </div>
                      </div>
                    </div>
                  </button>
                );
              })}
            </div>
          </div>
        )}
      </ScrollArea>
    </div>
  );
};
