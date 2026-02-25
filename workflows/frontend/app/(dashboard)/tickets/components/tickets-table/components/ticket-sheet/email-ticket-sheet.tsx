'use client';
import React, { useState, useRef, useEffect } from 'react';

// Internal Services and Utils
import { formatDuration } from '@/app/(dashboard)/utils';
// Internal Components
import { ScrollArea } from '@/components/ui/scroll-area';
import { Skeleton } from '@/components/ui/skeleton';
import { SheetDescription, SheetHeader, SheetTitle } from '@/components/ui/sheet';
// External Libraries
import { format } from 'date-fns';
import { Clock, ArrowRight, Copy, Mail, User, IdCard, FileText, TestTube } from 'lucide-react';
import { Button } from '@/components/ui/button';
import { handleCopyText } from '@/app/utils/userActions/clipboard/copyText';
import { Tabs, TabsList, TabsTrigger, TabsContent } from '@/components/ui/tabs';
import { StatusCell } from '@/app/(dashboard)/knowledge/shared/table-cells/status-cell';
import { useScrollAreaHeight } from './utils';
import { EmailMessageList } from '@/components/messages/emailMessages/emailMessages';
import { useAtomValue, useSetAtom, WritableAtom } from 'jotai';
import { BodySmall, Heading5, Heading6 } from '@/components/typography/brand';
import { WithIcon } from '@/components/typography/brand/Icon';
import { TextContainer } from '@/components/containers/TextContainer';
import { stringToSentenceCase } from '@/lib/strings/stringToSentenceCase';
import ObjectFormatter from '@/components/configs/objectFormatter';
import { deleteDocument } from '@/app/(dashboard)/mobile_numbers/actions';
import { toast } from 'sonner';
import { EmailTicket, TicketMedium } from '@/app/(dashboard)/tickets/types';
import useIsUserInGiga from '@/hooks/auth/useIsGigaEmployee';
import DeleteButton from '../delete-button';
import { useTickets, useTicketSheetData } from '@/app/(dashboard)/tickets/page.state';
import TestCaseDialog from '@/app/(dashboard)/agents/detail/components/sidebar/evaluation/components/test-case-dialog';
import { convertTicketToTestCase } from './utils';
import { useCreateTestCaseHandler } from './hooks';
import { getAgent } from '@/app/(dashboard)/agents/actions';
import { Agent } from '@/app/(dashboard)/agents/types';
import { Tooltip, TooltipContent, TooltipProvider, TooltipTrigger } from '@/components/ui/tooltip';
import { activeOrgTokenAtom } from '@/jotai/auth';

interface EmailTicketSheetProps {
  ticketAtom: WritableAtom<EmailTicket | null, [EmailTicket | null], void>;
}

export const EmailTicketSheet = ({ ticketAtom }: EmailTicketSheetProps) => {
  const [isExpanded, setIsExpanded] = useState(true);
  const [isTestCaseDialogOpen, setIsTestCaseDialogOpen] = useState(false);
  const [testCaseAgent, setTestCaseAgent] = useState<Agent | null>(null);
  const [activeTab, setActiveTab] = useState('transcript');
  const [underlineStyle, setUnderlineStyle] = useState({ left: 0, width: 0 });
  const contentRef = useRef<HTMLDivElement>(null);
  const tabsHeaderRef = useRef<HTMLDivElement>(null);
  const containerRef = useRef<HTMLDivElement>(null);
  const tabsListRef = useRef<HTMLDivElement>(null);
  const accessToken = useAtomValue(activeOrgTokenAtom);
  const isInGiga = useIsUserInGiga();
  const ticketFromAtom = useAtomValue(ticketAtom) as EmailTicket;
  const setSelectedTicket = useSetAtom(ticketAtom);
  const { refetch } = useTickets();

  const { ticket, isLoadingFullDetails } = useTicketSheetData<EmailTicket>({
    ticketId: ticketFromAtom?.conversation_id || null,
    ticketMedium: TicketMedium.EMAIL,
    ticketFromAtom,
    hasMessages: !!ticketFromAtom?.messages?.length,
  });

  const scrollAreaHeight = useScrollAreaHeight({
    contentRef,
    tabsHeaderRef,
    containerRef,
    isExpanded,
  });
  React.useEffect(() => {
    scrollAreaHeight.recalculate();
    // Height refs are not recalculated when new ticket is selected.
    // Do not remove the ticket dependency from the useEffect
  }, [ticket]);

  // Update underline position when active tab changes
  useEffect(() => {
    if (!tabsListRef.current) return;

    const activeButton = tabsListRef.current.querySelector(`[data-state="active"]`);
    if (activeButton) {
      const rect = activeButton.getBoundingClientRect();
      const listRect = tabsListRef.current.getBoundingClientRect();
      const left = rect.left - listRect.left + tabsListRef.current.scrollLeft;
      const width = rect.width;

      setUnderlineStyle({ left, width });
    }
  }, [activeTab, ticket]);

  function handleDeleteDocument() {
    if (accessToken && ticket?.conversation_id) {
      deleteDocument(accessToken, ticket.conversation_id, TicketMedium.EMAIL).then((success) => {
        if (success) {
          toast.success('Document deleted successfully');

          // Remove conversation_id query parameter from URL
          const url = new URL(window.location.href);
          url.searchParams.delete('conversation_id');
          window.history.replaceState({}, '', url.toString());

          // Refetch the tickets
          refetch();

          // Close the sheet by setting selectedTicket to null
          setSelectedTicket(null);
        } else {
          toast.error('Failed to delete document');
        }
      });
    }
  }

  const handleCreateTestCaseCore = useCreateTestCaseHandler();
  const handleCreateTestCase = async () => {
    await handleCreateTestCaseCore(
      ticket?.agent_id,
      (a) => setTestCaseAgent(a),
      setIsTestCaseDialogOpen,
    );
  };

  const handleTestCaseCreated = () => {
    setIsTestCaseDialogOpen(false);
    // Toast is shown by TestCaseDialog internally
  };

  if (!ticket || !('subject' in ticket)) return null;

  // Check if details exist
  const hasDetails = () => {
    return !!(
      ticket?.reason ||
      ticket?.subject ||
      ticket?.ticket_type ||
      (ticket?.tags && ticket.tags.length > 0)
    );
  };

  // Check if configuration exists
  const hasConfiguration = () => {
    return !!(ticket.agent_config && Object.keys(ticket.agent_config).length > 0);
  };

  return (
    <>
      <div className="flex flex-col h-full border-t pt-0" ref={containerRef}>
        <div className="px-4 flex flex-col h-full">
          <div ref={contentRef}>
            <div>
              <SheetHeader>
                <SheetTitle className="sr-only">Email details</SheetTitle>
                <SheetDescription className="sr-only">
                  View and manage details for this email, including transcript, session analysis,
                  and configuration.
                </SheetDescription>
                <TextContainer variant="heading-5" justify="between" direction="row">
                  <Heading5>
                    <WithIcon icon={<Mail />} iconSize="md">
                      Email details
                    </WithIcon>
                  </Heading5>
                  <div className="flex items-center">
                    {ticket.status && <StatusCell status={ticket.status} />}
                    <TooltipProvider>
                      <Tooltip>
                        <TooltipTrigger asChild>
                          <Button
                            variant="ghost"
                            size="icon"
                            onClick={handleCreateTestCase}
                            className="w-4 mr-1"
                          >
                            <TestTube className="h-4 w-4" />
                          </Button>
                        </TooltipTrigger>
                        <TooltipContent side="bottom" className="px-3 py-1.5">
                          Create Test Case
                        </TooltipContent>
                      </Tooltip>
                    </TooltipProvider>
                    {isInGiga && <DeleteButton onDelete={handleDeleteDocument} />}
                  </div>
                </TextContainer>
              </SheetHeader>
            </div>

            <TextContainer variant="body-sm">
              {/* Agent name and ID */}
              <BodySmall>
                <WithIcon icon={<User />}>
                  {ticket?.agent_name ? ticket?.agent_name : 'Ticket agent'} -
                  {ticket?.agent_version !== null && ticket?.agent_version !== undefined
                    ? ' v' + ticket.agent_version
                    : ' Draft'}
                </WithIcon>
              </BodySmall>

              {isExpanded && (
                <>
                  <BodySmall>
                    <WithIcon icon={<IdCard />}>
                      <span>
                        Agent: (
                        <span className="text-secondary">
                          {ticket.agent_id
                            ? ticket.agent_id.length > 10
                              ? `${ticket.agent_id.slice(0, 10)}...`
                              : `${ticket.agent_id}`
                            : 'unknown'}
                        </span>
                        )
                      </span>
                      {ticket?.agent_id && (
                        <Button
                          variant="ghost"
                          size="icon"
                          onClick={() => handleCopyText(ticket.agent_id, 'Agent ID')}
                          className="h-4 w-4 hover:bg-hover"
                        >
                          <Copy className="h-4 w-4" />
                        </Button>
                      )}
                    </WithIcon>

                    {ticket?.conversation_id && (
                      <WithIcon icon={<FileText />} className="ml-4">
                        <span>
                          Ticket ID: (
                          <span className="text-secondary">
                            {ticket?.conversation_id?.slice(0, 10)}
                            ...
                          </span>
                          )
                        </span>
                        <Button
                          variant="ghost"
                          size="icon"
                          onClick={() => handleCopyText(ticket?.conversation_id, 'Ticket ID')}
                          className="h-4 w-4 hover:bg-hover"
                        >
                          <Copy className="h-4 w-4" />
                        </Button>
                      </WithIcon>
                    )}
                  </BodySmall>

                  {/* Email Information */}
                  {ticket?.email_from?.email && (
                    <BodySmall>
                      <WithIcon icon={<Mail />}>
                        <span className="font-medium">{ticket.email_from.email}</span>
                        {ticket?.email_to?.email && (
                          <>
                            <ArrowRight className="h-3 w-3 text-muted-foreground" />
                            <span className="font-medium">{ticket.email_to.email}</span>
                          </>
                        )}
                      </WithIcon>
                    </BodySmall>
                  )}

                  <BodySmall>
                    <WithIcon icon={<Clock />}>
                      {ticket.created_at
                        ? format(new Date(ticket.created_at), 'MMM dd, yyyy HH:mm')
                        : null}
                      {ticket.finished_at
                        ? `${' - ' + format(new Date(ticket.finished_at), 'MMM dd, yyyy HH:mm')}`
                        : null}
                      {ticket.duration_seconds
                        ? `${' (' + formatDuration(ticket.duration_seconds || 0) + ')'}`
                        : null}
                    </WithIcon>
                  </BodySmall>

                  {/* Subject Section */}
                  {ticket?.subject && (
                    <TextContainer variant="heading-6" isBorder={true}>
                      <Heading6>Subject</Heading6>
                      <BodySmall>{stringToSentenceCase(ticket.subject)}</BodySmall>
                    </TextContainer>
                  )}
                </>
              )}
            </TextContainer>
          </div>

          <Tabs
            value={activeTab}
            onValueChange={setActiveTab}
            className="w-full relative mt-4 flex flex-col flex-1"
          >
            <div className="relative border-b border-border">
              <TabsList
                className="flex w-full overflow-x-auto overflow-y-hidden whitespace-nowrap bg-transparent relative justify-start rounded-none [&::-webkit-scrollbar]:hidden [-ms-overflow-style:none] [scrollbar-width:none]"
                ref={(el: HTMLDivElement | null) => {
                  if (el) {
                    (tabsHeaderRef as React.MutableRefObject<HTMLDivElement | null>).current = el;
                    (tabsListRef as React.MutableRefObject<HTMLDivElement | null>).current = el;
                  }
                }}
              >
                <TabsTrigger
                  value="transcript"
                  className="relative data-[state=active]:text-primary data-[state=active]:shadow-none data-[state=active]:bg-transparent rounded-none transition-colors w-max mr-6"
                >
                  Transcript
                </TabsTrigger>

                {hasDetails() && (
                  <TabsTrigger
                    value="details"
                    className="relative data-[state=active]:text-primary data-[state=active]:shadow-none data-[state=active]:bg-transparent rounded-none transition-colors w-max mr-6"
                  >
                    Details
                  </TabsTrigger>
                )}

                {hasConfiguration() && (
                  <TabsTrigger
                    value="configuration"
                    className="relative data-[state=active]:text-primary data-[state=active]:shadow-none data-[state=active]:bg-transparent rounded-none transition-colors w-max"
                  >
                    Configuration
                  </TabsTrigger>
                )}
                {/* Sliding underline indicator */}
                <div
                  className="absolute bottom-0 h-[3px] bg-primary transition-all duration-300 ease-out pointer-events-none"
                  style={{
                    left: `${underlineStyle.left}px`,
                    width: `${underlineStyle.width}px`,
                  }}
                />
              </TabsList>
            </div>

            <TabsContent value="transcript" className="mt-4 flex-1 ">
              <ScrollArea className="pr-4" style={{ height: scrollAreaHeight.value }}>
                <div>
                  {isLoadingFullDetails ? (
                    // Loading skeleton for email transcript
                    <div className="flex flex-col gap-4">
                      {[...Array(3)].map((_, i) => (
                        <div key={i} className="border rounded-lg p-4 space-y-3">
                          <div className="flex items-center gap-3">
                            <Skeleton className="w-10 h-10 rounded-full" />
                            <div className="flex-1 space-y-2">
                              <Skeleton className="h-3 w-32" />
                              <Skeleton className="h-2 w-48" />
                            </div>
                          </div>
                          <div className="space-y-2 pl-13">
                            <Skeleton className="h-3 w-full" />
                            <Skeleton className="h-3 w-5/6" />
                            <Skeleton className="h-3 w-4/6" />
                          </div>
                        </div>
                      ))}
                    </div>
                  ) : ticket?.messages?.length > 0 ? (
                    <EmailMessageList messages={ticket.messages} />
                  ) : (
                    <p className="text-sm text-muted-foreground">
                      No conversation history available.
                    </p>
                  )}
                  <div className="h-8" />
                </div>
              </ScrollArea>
            </TabsContent>

            <TabsContent value="details" className="mt-4 flex-1 ">
              <ScrollArea className="pr-4" style={{ height: scrollAreaHeight.value }}>
                <div className="flex flex-col gap-4">
                  {/* Ticket Type Section */}
                  {ticket?.ticket_type && (
                    <TextContainer variant="heading-6">
                      <Heading6>Ticket Type</Heading6>
                      <BodySmall>{stringToSentenceCase(ticket.ticket_type)}</BodySmall>
                    </TextContainer>
                  )}

                  {/* Reason Section */}
                  {ticket?.reason && (
                    <TextContainer variant="heading-6">
                      <Heading6>Reason</Heading6>
                      <BodySmall>{stringToSentenceCase(ticket.reason)}</BodySmall>
                    </TextContainer>
                  )}

                  {/* Tags Section */}
                  {ticket?.tags && ticket?.tags?.length > 0 && (
                    <TextContainer variant="heading-6">
                      <Heading6>Tags</Heading6>
                      <BodySmall>
                        {ticket.tags.map((tag) => stringToSentenceCase(tag)).join(', ')}
                      </BodySmall>
                    </TextContainer>
                  )}

                  {/* Signals Section */}
                  {/* Signals removed */}
                </div>
              </ScrollArea>
            </TabsContent>

            <TabsContent value="configuration" className="mt-4 flex-1 ">
              <ScrollArea className="pr-4" style={{ height: scrollAreaHeight.value }}>
                <div className="flex flex-col gap-4">
                  {/* Agent Configuration */}
                  {ticket.agent_config && (
                    <div className="px-3 pb-4">
                      <ObjectFormatter config={ticket.agent_config} keysToDisplay={[]} />
                    </div>
                  )}
                </div>
              </ScrollArea>
            </TabsContent>
          </Tabs>
        </div>
      </div>

      {/* Test Case Creation Dialog */}
      {ticket && testCaseAgent && (
        <TestCaseDialog
          key={ticket.conversation_id}
          mode="create"
          testCase={convertTicketToTestCase(ticket)}
          isOpen={isTestCaseDialogOpen}
          onOpenChange={setIsTestCaseDialogOpen}
          onCreated={handleTestCaseCreated}
          agent={testCaseAgent}
        />
      )}
    </>
  );
};
