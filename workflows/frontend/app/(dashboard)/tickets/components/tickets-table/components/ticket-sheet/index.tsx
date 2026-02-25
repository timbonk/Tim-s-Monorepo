'use client';

import { VoiceTicketSheet } from './voice-ticket-sheet';
import { ChatTicketSheet } from './chat-ticket-sheet';
import { EmailTicketSheet } from './email-ticket-sheet';
import { TrpcTicketSheet } from './trpc-ticket-sheet';
import type { ChatTicket, EmailTicket, VoiceTicket } from '@/app/(dashboard)/tickets/types';
import { Sheet, SheetContent } from '@/components/ui/sheet';
import { useAtom, useAtomValue, WritableAtom } from 'jotai';
import { selectedTicketAtom, selectedTicketIndexAtom, trpcEnabledAtom } from '@/jotai/tickets';
import { ArrowDown, ArrowUp } from 'lucide-react';
import { Body } from '@/components/typography/brand';
import { useTicketNavigation, useTicketSheetUrlSync } from './hooks';

interface TicketSheetProps {
  isOpen: boolean;
  onClose: () => void;
  pagination: {
    currentPage: number;
    totalPages: number;
    onPageChange: (page: number) => void;
    rowsPerPage: number;
  };
  ticketIndexAtom?: WritableAtom<number | null, [number | null], void>;
  ticketAtom?: WritableAtom<
    ChatTicket | VoiceTicket | EmailTicket | null,
    [ChatTicket | VoiceTicket | EmailTicket | null],
    void
  >;
  tickets?: Array<ChatTicket | VoiceTicket | EmailTicket>;
  enableKeyboardNavigation?: boolean;
}

export const TicketSheet = ({
  isOpen,
  onClose,
  pagination,
  ticketAtom = selectedTicketAtom,
  ticketIndexAtom = selectedTicketIndexAtom,
  tickets = [],
  enableKeyboardNavigation = true,
}: TicketSheetProps) => {
  const selectedTicket = useAtomValue<ChatTicket | VoiceTicket | EmailTicket | null>(ticketAtom);
  const [ticketIndex, setTicketIndex] = useAtom(ticketIndexAtom);
  const useTrpc = useAtomValue(trpcEnabledAtom);

  // Initialize keyboard navigation (use provided atoms when present)
  useTicketNavigation({
    pagination,
    ticketIndexAtom,
    selectedTicketAtom: ticketAtom,
    tickets,
    enabled: enableKeyboardNavigation,
  });

  // const recordingTimestampRef = useRef<number | null>(null);

  // Capture recording_timestamp from URL when component mounts
  // useEffect(() => {
  //     const timestampParam = searchParams.get('recording_timestamp');
  //     if (timestampParam) {
  //         const timestamp = parseInt(timestampParam, 10);
  //         if (!isNaN(timestamp)) {
  //             recordingTimestampRef.current = timestamp;
  //         }
  //     }
  // }, [searchParams]);

  // Handle URL synchronization
  useTicketSheetUrlSync(isOpen, selectedTicket, tickets, setTicketIndex);

  // Create the navigation hint component
  const navigationHint = (
    <div className="flex items-center gap-2 text-sm text-secondary">
      <Body>Use</Body>
      <div className="flex items-center justify-center w-6 h-6 border border-border rounded">
        <ArrowUp className="h-4 w-4" />
      </div>
      <div className="flex items-center justify-center w-6 h-6 border border-border rounded">
        <ArrowDown className="h-4 w-4" />
      </div>
      <Body>to navigate</Body>
    </div>
  );

  if (!selectedTicket) return null;

  return (
    <Sheet open={isOpen} onOpenChange={onClose}>
      <SheetContent side="right" className="w-full !max-w-[600px] p-0">
        {(() => {
          const ticketExists = tickets?.some((ticket) => {
            if ('call_id' in selectedTicket && 'call_id' in ticket) {
              return ticket.call_id === selectedTicket.call_id;
            }
            if ('conversation_id' in selectedTicket && 'conversation_id' in ticket) {
              return ticket.conversation_id === selectedTicket.conversation_id;
            }
            return false;
          });

          return (
            ticketExists && (
              <div className="absolute left-4 top-2 flex items-center">{navigationHint}</div>
            )
          );
        })()}
        {useTrpc ? (
          <TrpcTicketSheet
            conversationId={
              'call_id' in selectedTicket ? selectedTicket.call_id : selectedTicket.conversation_id
            }
            onClose={onClose}
          />
        ) : 'call_id' in selectedTicket ? (
          <VoiceTicketSheet
            ticketAtom={ticketAtom as WritableAtom<VoiceTicket | null, [VoiceTicket | null], void>}
          />
        ) : 'subject' in selectedTicket ? (
          <EmailTicketSheet
            ticketAtom={ticketAtom as WritableAtom<EmailTicket | null, [EmailTicket | null], void>}
          />
        ) : (
          <ChatTicketSheet
            ticketAtom={ticketAtom as WritableAtom<ChatTicket | null, [ChatTicket | null], void>}
          />
        )}
      </SheetContent>
    </Sheet>
  );
};
