'use client';

import React, { useEffect, useMemo, useState } from 'react';
import { useAtomValue } from 'jotai';
import { activeOrgTokenAtom } from '@/jotai/auth';
import { Button } from '@/components/ui/button';
import { Skeleton } from '@/components/ui/skeleton';
import { BodySmall } from '@/components/typography/brand';
import { MessageList } from '@/app/(dashboard)/agents/detail/components/side-windows/voice-chat/components/message-list';
import type { VoiceTicket } from '@/app/(dashboard)/tickets/types';
import { getTickets } from '@/app/(dashboard)/tickets/actions';
import { DEFAULT_TICKET_FILTER } from '@/app/(dashboard)/tickets/constants';
import { TicketMedium } from '@/app/(dashboard)/tickets/types';
import { APP_ROUTES } from '@/app/routes';
import { ExternalLink, Loader2 } from 'lucide-react';

interface OutboundTranscriptTabProps {
  callId: string;
  enabled?: boolean;
}

export const OutboundTranscriptTab: React.FC<OutboundTranscriptTabProps> = ({
  callId,
  enabled = true,
}) => {
  const accessToken = useAtomValue(activeOrgTokenAtom);
  const [outboundCall, setOutboundCall] = useState<VoiceTicket | null>(null);
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let isCancelled = false;
    async function run() {
      if (!accessToken || !callId || !enabled) return;
      setIsLoading(true);
      setError(null);
      try {
        const resp = await getTickets(accessToken, {
          ...DEFAULT_TICKET_FILTER,
          ticket_medium: TicketMedium.VOICE,
          conversation_ids: [callId],
          items_per_page: 1,
          page: 1,
        });
        const first = (resp?.tickets && resp.tickets[0]) || null;
        if (!isCancelled) setOutboundCall(first as VoiceTicket | null);
      } catch (e: unknown) {
        const message = e instanceof Error ? e.message : 'Failed to load outbound call';
        if (!isCancelled) setError(message);
      } finally {
        if (!isCancelled) setIsLoading(false);
      }
    }
    run();
    return () => {
      isCancelled = true;
    };
  }, [accessToken, callId, enabled]);

  const ticketsRoot = useMemo(() => APP_ROUTES.TICKETS.ROOT, []);

  return (
    <div className="space-y-4">
      <div className="flex items-center justify-between">
        <Button
          variant="outline"
          onClick={() => {
            const href = `${ticketsRoot}?call_id=${encodeURIComponent(callId)}`;
            window.open(href, '_blank');
          }}
        >
          <ExternalLink className="h-4 w-4 mr-2" />
          Go to outbound ticket
        </Button>
        <div />
      </div>

      {isLoading && (
        <div className="space-y-2">
          <div className="flex items-center gap-2 text-muted-foreground">
            <Loader2 className="h-4 w-4 animate-spin" />
            <BodySmall>Loading transcript…</BodySmall>
          </div>
          <Skeleton className="h-28 w-full" />
        </div>
      )}

      {error && <BodySmall className="text-red-500">{error}</BodySmall>}

      {!isLoading && !error && outboundCall && (
        <div className="space-y-3">
          {Array.isArray(outboundCall.messages) && outboundCall.messages.length > 0 ? (
            <MessageList
              key={outboundCall.call_id}
              messages={outboundCall.messages.map((m: any) => ({
                ...m,
                tool_calls: m.tool_calls || [],
              }))}
              isShowTimestamp={true}
              isEnableTranslations={true}
              onTimeClick={() => {}}
            />
          ) : (
            <BodySmall className="text-muted-foreground">
              Transcript not found or still being processed.
            </BodySmall>
          )}
        </div>
      )}

      {!isLoading && !error && !outboundCall && (
        <BodySmall className="text-muted-foreground">
          Outbound ticket not found or still being processed.
        </BodySmall>
      )}
    </div>
  );
};

export default OutboundTranscriptTab;
