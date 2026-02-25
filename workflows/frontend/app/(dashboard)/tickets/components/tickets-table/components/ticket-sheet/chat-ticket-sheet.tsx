'use client';

// Internal Services and Utils
import { formatDuration } from '@/app/(dashboard)/utils';
// Internal Components
import { ScrollArea } from '@/components/ui/scroll-area';
import { Skeleton } from '@/components/ui/skeleton';
import { SheetDescription, SheetHeader, SheetTitle } from '@/components/ui/sheet';
import { MessageList } from '@/app/(dashboard)/agents/detail/components/side-windows/voice-chat/components/message-list';
// External Libraries
import { format } from 'date-fns';
import {
  Clock,
  Copy,
  IdCard,
  MessageSquare,
  User,
  FileText,
  Tag,
  ChevronRight,
  Target,
  TestTube,
  ClipboardCheck,
  ThumbsUp,
  ThumbsDown,
} from 'lucide-react';
import { Button } from '@/components/ui/button';
import { handleCopyText } from '@/app/utils/userActions/clipboard/copyText';
import { StatusCell } from '@/app/(dashboard)/knowledge/shared/table-cells/status-cell';
import { Tabs, TabsList, TabsTrigger, TabsContent } from '@/components/ui/tabs';
import { Tooltip, TooltipContent, TooltipProvider, TooltipTrigger } from '@/components/ui/tooltip';
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from '@/components/ui/dialog';
import { Textarea } from '@/components/ui/textarea';
import React, { useState, useRef, useEffect, useCallback } from 'react';
import { useScrollAreaHeight } from './utils';
import { useAtomValue, useSetAtom, WritableAtom } from 'jotai';
import {
  ChatTicket,
  TicketMedium,
  HallucinationSeverity,
  TicketCustomField,
} from '@/app/(dashboard)/tickets/types';
import ObjectFormatter from '@/components/configs/objectFormatter';
import { BodySmall, Heading5, Heading6 } from '@/components/typography/brand';
import { WithIcon } from '@/components/typography/brand/Icon';
import { TextContainer } from '@/components/containers/TextContainer';
import { stringToSentenceCase } from '@/lib/strings/stringToSentenceCase';
import { SentimentChip } from '@/components/chips/SentimentChip';
import { toast } from 'sonner';
import { deleteDocument } from '@/app/(dashboard)/mobile_numbers/actions';
import { activeOrgTokenAtom } from '@/jotai/auth';
import DeleteButton from '../delete-button';
import useIsUserInGiga from '@/hooks/auth/useIsGigaEmployee';
import { useTickets, useTicketSheetData } from '@/app/(dashboard)/tickets/page.state';
import { ResolutionStatusBadge } from '@/components/chips/ResolutionChip';
import { createQATicket } from '@/app/(dashboard)/qa/actions';
import { CreateQATicketDialog } from '@/app/(dashboard)/qa/components/create-qa-ticket-dialog';
import TestCaseDialog from '@/app/(dashboard)/agents/detail/components/sidebar/evaluation/components/test-case-dialog';
import { convertTicketToTestCase } from './utils';
import { useCreateTestCaseHandler } from './hooks';
import { useSearchParams } from 'next/navigation';
import { getAgent } from '@/app/(dashboard)/agents/actions';
import { Agent, MessageRole } from '@/app/(dashboard)/agents/types';
import { Badge } from '@/components/ui/badge';
import {
  submitCustomFieldFeedback,
  getFeedbackByTicket,
  CustomFieldFeedbackResponse,
} from '@/app/(dashboard)/custom_fields/actions';
import { CustomFieldType } from '@/app/(dashboard)/custom_fields/types';

interface ChatTicketSheetProps {
  ticketAtom: WritableAtom<ChatTicket | null, [ChatTicket | null], void>;
}

export const ChatTicketSheet = ({ ticketAtom }: ChatTicketSheetProps) => {
  const [isExpanded, setIsExpanded] = useState(true);
  const [isSummaryExpanded, setIsSummaryExpanded] = useState(false);
  const [isQADialogOpen, setIsQADialogOpen] = useState(false);
  const [isCreatingQA, setIsCreatingQA] = useState(false);
  const [isTestCaseDialogOpen, setIsTestCaseDialogOpen] = useState(false);
  const [testCaseAgent, setTestCaseAgent] = useState<Agent | null>(null);
  const [activeTab, setActiveTab] = useState('transcript');
  const [underlineStyle, setUnderlineStyle] = useState({ left: 0, width: 0 });
  const [feedbackDialogOpen, setFeedbackDialogOpen] = useState(false);
  const [feedbackReason, setFeedbackReason] = useState('');
  const [selectedCustomField, setSelectedCustomField] = useState<TicketCustomField | null>(null);
  const [feedbackSubmitting, setFeedbackSubmitting] = useState<Record<string, boolean>>({});
  const [existingFeedback, setExistingFeedback] = useState<
    Record<string, { is_correct: boolean; reason: string }>
  >({});
  const contentRef = useRef<HTMLDivElement>(null);
  const tabsHeaderRef = useRef<HTMLDivElement>(null);
  const containerRef = useRef<HTMLDivElement>(null);
  const tabsListRef = useRef<HTMLDivElement>(null);
  const isInGiga = useIsUserInGiga();
  const ticketFromAtom = useAtomValue(ticketAtom) as ChatTicket;
  const setSelectedTicket = useSetAtom(ticketAtom);
  const { refetch } = useTickets();
  const searchParams = useSearchParams();

  const { ticket, isLoadingFullDetails } = useTicketSheetData<ChatTicket>({
    ticketId: ticketFromAtom?.conversation_id || null,
    ticketMedium: TicketMedium.CHAT,
    ticketFromAtom,
    hasMessages: !!ticketFromAtom?.messages?.length,
  });

  const accessToken = useAtomValue(activeOrgTokenAtom);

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

  // Fetch existing feedback when ticket changes
  useEffect(() => {
    const loadExistingFeedback = async () => {
      if (!ticket || !accessToken || !ticket.conversation_id) return;

      try {
        const feedbacks = await getFeedbackByTicket(accessToken, ticket.conversation_id);
        const feedbackMap: Record<string, { is_correct: boolean; reason: string }> = {};

        for (const fb of feedbacks) {
          feedbackMap[fb.custom_field_name] = {
            is_correct: fb.is_correct,
            reason: fb.reason,
          };
        }

        setExistingFeedback(feedbackMap);
      } catch (error) {
        console.error('Error loading existing feedback:', error);
        // Don't show toast for this error as it's not critical
      }
    };

    loadExistingFeedback();
  }, [ticket?.conversation_id, accessToken]);

  // Custom field feedback handlers
  const submitFeedback = useCallback(
    async (customField: TicketCustomField, isCorrect: boolean, reason?: string) => {
      if (!ticket || !accessToken || !ticket.conversation_id) {
        toast.error('Missing ticket or authentication');
        return;
      }

      const fieldKey = customField.name;
      if (!fieldKey) {
        toast.error('Invalid custom field');
        return;
      }

      setFeedbackSubmitting((prev) => ({ ...prev, [fieldKey]: true }));

      try {
        const response: CustomFieldFeedbackResponse = await submitCustomFieldFeedback(
          accessToken,
          customField,
          ticket.conversation_id,
          TicketMedium.CHAT,
          isCorrect,
          reason,
        );

        // Update existing feedback state
        setExistingFeedback((prev) => ({
          ...prev,
          [fieldKey]: { is_correct: isCorrect, reason: reason || '' },
        }));

        const isUpdated = response.updated;
        if (isUpdated) {
          toast.success('Feedback updated!');
        } else {
          toast.success(isCorrect ? 'Positive feedback submitted!' : 'Feedback submitted!');
        }
      } catch (error) {
        console.error('Error submitting feedback:', error);
        toast.error(error instanceof Error ? error.message : 'Failed to submit feedback');
        throw error; // Re-throw to let caller handle dialog state
      } finally {
        setFeedbackSubmitting((prev) => ({ ...prev, [fieldKey]: false }));
      }
    },
    [ticket, accessToken],
  );

  const handleThumbsUp = useCallback(
    async (customField: TicketCustomField) => {
      try {
        await submitFeedback(customField, true);
      } catch {
        // Error toast already shown inside submitFeedback
      }
    },
    [submitFeedback],
  );

  const handleThumbsDown = useCallback((customField: TicketCustomField) => {
    setSelectedCustomField(customField);
    setFeedbackReason('');
    setFeedbackDialogOpen(true);
  }, []);

  const onDialogSubmit = useCallback(async () => {
    if (!selectedCustomField) return;

    try {
      await submitFeedback(selectedCustomField, false, feedbackReason);
      // Only close and clear if submission succeeds
      setFeedbackDialogOpen(false);
      setSelectedCustomField(null);
      setFeedbackReason('');
    } catch (error) {
      // Error already shown in submitFeedback, dialog stays open for retry
    }
  }, [selectedCustomField, feedbackReason, submitFeedback]);

  function handleDeleteDocument() {
    if (accessToken && ticket?.conversation_id) {
      deleteDocument(accessToken, ticket.conversation_id, TicketMedium.CHAT).then((success) => {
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

  const handleCreateQATicket = async () => {
    if (!accessToken || !ticket?.conversation_id || !ticket?.agent_id) {
      toast.error('Missing required information to create QA ticket');
      return;
    }

    setIsQADialogOpen(true);
  };

  const handleQADialogSubmit = async (formData: {
    agent_id: string;
    ticket_id: string;
    ticket_medium: string;
    reviewer_name: string;
    call_notes: string;
    priority: string;
    status: string;
    review_comments: string;
    is_giga_only?: boolean;
  }) => {
    if (!accessToken || !ticket?.conversation_id || !ticket?.agent_id) {
      toast.error('Missing required information to create QA ticket');
      return;
    }

    setIsCreatingQA(true);

    try {
      const qaTicket = await createQATicket(accessToken, formData);

      toast.success('QA ticket created successfully');
      setIsQADialogOpen(false);
    } catch (error) {
      console.error('Error creating QA ticket:', error);
      toast.error(`Error: ${error instanceof Error ? error.message : String(error)}`);
    } finally {
      setIsCreatingQA(false);
    }
  };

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

  if (!ticket || !('messages' in ticket)) return null;

  const sentiment = ticket.session_analysis?.sentiment;
  const firstNonToolMessage = ticket?.messages?.find(
    (message) => message.role !== MessageRole.TOOL,
  );
  const variableStoreData = firstNonToolMessage?.variable_store ?? {};

  // Check if details exist
  const hasDetails = () => {
    return !!(
      ticket?.reason ||
      ticket?.notes ||
      ticket?.ticket_type ||
      (ticket?.session_analysis?.tags && ticket?.session_analysis?.tags?.length > 0) ||
      ticket?.session_analysis?.resolution_status ||
      Object.keys(variableStoreData).length > 0 ||
      (ticket?.chat_tags && ticket?.chat_tags?.length > 0) ||
      ticket?.intent ||
      ticket?.environment ||
      ticket?.experiment_name ||
      (Array.isArray(ticket?.session_analysis?.custom_fields) &&
        ticket?.session_analysis?.custom_fields?.length > 0)
    );
  };

  // Add a function to check if agent_config exists and is not empty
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
                <SheetTitle className="sr-only">Chat details</SheetTitle>
                <SheetDescription className="sr-only">
                  View and manage details for this conversation, including transcript, session
                  analysis, and configuration.
                </SheetDescription>
                <TextContainer variant="heading-5" justify="between" direction="row">
                  <Heading5>
                    <WithIcon icon={<MessageSquare />} iconSize="md">
                      Chat details
                    </WithIcon>
                  </Heading5>
                  <TooltipProvider>
                    <div className="flex items-center">
                      {sentiment && (
                        <div className="px-0">
                          <SentimentChip
                            sentiment={sentiment}
                            reasoning={ticket?.session_analysis?.sentiment_reasoning}
                          />
                        </div>
                      )}
                      {ticket.status && <StatusCell status={ticket.status} />}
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
                      <Tooltip>
                        <TooltipTrigger asChild>
                          <Button
                            variant="ghost"
                            size="icon"
                            onClick={handleCreateQATicket}
                            className="w-4 mr-1"
                          >
                            <ClipboardCheck className="h-4 w-4" />
                          </Button>
                        </TooltipTrigger>
                        <TooltipContent side="bottom" className="px-3 py-1.5">
                          Create QA Ticket
                        </TooltipContent>
                      </Tooltip>
                      {isInGiga && <DeleteButton onDelete={handleDeleteDocument} />}
                    </div>
                  </TooltipProvider>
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

              {ticket?.experiment_name && (
                <BodySmall>
                  <WithIcon icon={<TestTube />}>
                    {ticket.experiment_name}{' '}
                    {ticket.traffic_percentage ? `(${ticket.traffic_percentage}% traffic)` : ''}
                  </WithIcon>
                </BodySmall>
              )}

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

                  {/* Session Analysis */}
                  {ticket?.session_analysis?.summary && (
                    <div className="flex flex-col gap-2">
                      <TextContainer variant="heading-6" isBorder={true}>
                        <SummaryTabs
                          generalSummary={ticket?.session_analysis?.summary}
                          transferSummary={ticket?.session_analysis?.transfer_summary}
                          isInGiga={isInGiga}
                          isSummaryExpanded={isSummaryExpanded}
                          setIsSummaryExpanded={setIsSummaryExpanded}
                        />
                      </TextContainer>

                      {(ticket.session_analysis ||
                        ticket?.intent ||
                        ticket?.environment ||
                        ticket?.chat_tags ||
                        ticket?.experiment_name) && (
                        <TagsRow
                          session_analysis={ticket.session_analysis || {}}
                          intent={ticket?.intent}
                          environment={ticket?.environment}
                          chat_tags={ticket?.chat_tags}
                          experiment_name={ticket?.experiment_name}
                          traffic_percentage={ticket?.traffic_percentage}
                          reason={ticket?.reason}
                        />
                      )}
                    </div>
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

                {ticket.hallucination_beta?.result &&
                  (isInGiga ||
                    ticket.hallucination_beta.severity === HallucinationSeverity.HIGH) && (
                    <TabsTrigger
                      value="hallucinations"
                      className="relative data-[state=active]:text-primary data-[state=active]:shadow-none data-[state=active]:bg-transparent rounded-none transition-colors w-max mr-6"
                    >
                      Hallucinations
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

            <TabsContent value="transcript" className="mt-4 flex-1">
              <ScrollArea className="pr-4" style={{ height: scrollAreaHeight.value }}>
                <div>
                  {isLoadingFullDetails ? (
                    // Loading skeleton for transcript
                    <div className="flex flex-col gap-4">
                      {[...Array(6)].map((_, i) => (
                        <div
                          key={i}
                          className={`flex gap-3 ${i % 2 === 0 ? '' : 'flex-row-reverse'}`}
                        >
                          <Skeleton className="w-8 h-8 rounded-full shrink-0" />
                          <div
                            className={`flex flex-col gap-2 ${i % 2 === 0 ? 'items-start' : 'items-end'} flex-1`}
                          >
                            <Skeleton className="h-3 w-16" />
                            <Skeleton
                              className={`h-16 ${i % 2 === 0 ? 'w-3/4' : 'w-2/3'} rounded-lg`}
                            />
                          </div>
                        </div>
                      ))}
                    </div>
                  ) : ticket?.messages?.length > 0 ? (
                    <MessageList
                      key={ticket.conversation_id}
                      messages={ticket.messages}
                      isEnableTranslations={true}
                      ticketId={ticket.conversation_id}
                      ticketMedium="chat"
                    />
                  ) : (
                    <p className="text-sm text-muted-foreground">
                      No conversation history available.
                    </p>
                  )}
                  <div className="h-8" />
                </div>
              </ScrollArea>
            </TabsContent>

            <TabsContent value="details" className="mt-4 flex-1">
              <ScrollArea className="pr-4" style={{ height: scrollAreaHeight.value }}>
                <div className="flex flex-col gap-4">
                  {/* Resolution Reasoning Section */}
                  {isInGiga && ticket?.session_analysis?.resolution_reasoning && (
                    <TextContainer variant="heading-6">
                      <Heading6>Resolution Reasoning</Heading6>
                      <BodySmall>
                        <ul className="list-disc pl-4 text-xs space-y-1">
                          {ticket?.session_analysis?.resolution_reasoning?.map((reason, index) => (
                            <li key={index}>{reason}</li>
                          ))}
                        </ul>
                      </BodySmall>
                    </TextContainer>
                  )}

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

                  {ticket?.notes && (
                    <TextContainer variant="heading-6">
                      <Heading6>Notes</Heading6>
                      <BodySmall>
                        {Array.isArray(ticket.notes)
                          ? ticket.notes.map((note) => stringToSentenceCase(note)).join(', ')
                          : stringToSentenceCase(ticket.notes)}
                      </BodySmall>
                    </TextContainer>
                  )}

                  {/* Signals removed */}

                  {/* Injected Scenarios Section - Giga Only */}
                  {isInGiga &&
                    ticket.messages?.some(
                      (m) => m.injected_scenario_ids && m.injected_scenario_ids.length > 0,
                    ) && (
                      <TextContainer variant="heading-6">
                        <Heading6>Injected Scenarios (DPI)</Heading6>
                        <BodySmall className="text-xs text-muted-foreground mb-2">
                          Scenarios dynamically injected during conversation
                        </BodySmall>
                        <div className="mt-2 space-y-2">
                          {ticket.messages.map((msg, idx) => {
                            if (
                              !msg.injected_scenario_ids ||
                              msg.injected_scenario_ids.length === 0
                            ) {
                              return null;
                            }
                            return (
                              <div
                                key={idx}
                                className="flex items-center gap-2 text-sm rounded-md bg-purple-50 dark:bg-purple-900/40 border border-purple-200 dark:border-purple-700/30 px-3 py-2 flex-wrap"
                              >
                                <span className="text-purple-700 dark:text-purple-300 font-medium">
                                  {msg.injected_scenario_ids.length === 1
                                    ? 'Scenario'
                                    : 'Scenarios'}
                                </span>
                                {msg.injected_scenario_ids.map((id, i) => (
                                  <Badge
                                    key={i}
                                    variant="outline"
                                    className="text-xs bg-purple-100 dark:bg-purple-800/40 border border-purple-200 dark:border-purple-600/30 text-purple-700 dark:text-purple-300"
                                  >
                                    {id}
                                  </Badge>
                                ))}
                                <span className="text-purple-700/70 dark:text-purple-300/70 text-xs">
                                  injected on turn {idx}
                                </span>
                              </div>
                            );
                          })}
                        </div>
                      </TextContainer>
                    )}

                  {/* Intent Section */}
                  {ticket?.intent && (
                    <TextContainer variant="heading-6">
                      <Heading6>Intent</Heading6>
                      <BodySmall>{stringToSentenceCase(ticket.intent)}</BodySmall>
                    </TextContainer>
                  )}

                  {/* Environment Section */}
                  {ticket?.environment && ticket?.environment !== 'prod' && (
                    <TextContainer variant="heading-6">
                      <Heading6>Environment</Heading6>
                      <BodySmall>
                        {ticket.environment === 'dev'
                          ? 'Development'
                          : stringToSentenceCase(ticket.environment)}
                      </BodySmall>
                    </TextContainer>
                  )}

                  {/* Chat Tags Section */}
                  {ticket?.chat_tags && ticket?.chat_tags?.length > 0 && (
                    <TextContainer variant="heading-6">
                      <Heading6>Chat Tags</Heading6>
                      <BodySmall>
                        {ticket.chat_tags.map((tag) => stringToSentenceCase(tag)).join(', ')}
                      </BodySmall>
                    </TextContainer>
                  )}

                  {/* Session Analysis Tags Section */}
                  {ticket?.session_analysis?.tags && ticket?.session_analysis?.tags?.length > 0 && (
                    <TextContainer variant="heading-6">
                      <Heading6>Session Tags</Heading6>
                      <BodySmall>
                        {ticket?.session_analysis?.tags
                          .map((tag) => stringToSentenceCase(tag))
                          .join(', ')}
                      </BodySmall>
                    </TextContainer>
                  )}

                  {/* Initialization Values Section */}
                  {Object.keys(variableStoreData).length > 0 && (
                    <TextContainer variant="heading-6">
                      <Heading6>Initialization Values</Heading6>
                      <div>
                        <ObjectFormatter
                          config={variableStoreData as Record<string, unknown>}
                          keysToDisplay={[]}
                        />
                      </div>
                    </TextContainer>
                  )}

                  {/* Custom Fields Section */}
                  {Array.isArray(ticket?.session_analysis?.custom_fields) &&
                    ticket?.session_analysis?.custom_fields?.length > 0 && (
                      <TextContainer variant="heading-6">
                        <Heading6>Custom Fields</Heading6>
                        <div className="mt-2 space-y-2">
                          {ticket?.session_analysis?.custom_fields?.map((cf, idx: number) => {
                            const name: string = cf?.name || `Field ${idx + 1}`;
                            const type: CustomFieldType | '' = cf?.field_type || '';
                            // Pick the populated value by type
                            let value: any = undefined;
                            if (
                              type === CustomFieldType.STRING ||
                              type === CustomFieldType.SELECTOR
                            ) {
                              value = cf?.string_val;
                            } else if (type === CustomFieldType.NUMBER) {
                              value = cf?.number_val;
                            } else if (type === CustomFieldType.BOOLEAN) {
                              value = cf?.boolean_val;
                            } else if (type === CustomFieldType.OBJECT) {
                              value = cf?.json_val;
                            }

                            // Skip if somehow empty (defensive)
                            if (
                              value === undefined ||
                              value === null ||
                              (typeof value === 'string' && value.trim() === '') ||
                              (typeof value === 'object' &&
                                !Array.isArray(value) &&
                                Object.keys(value || {}).length === 0)
                            ) {
                              return null;
                            }

                            const fieldKey = name;
                            const isSubmitting = feedbackSubmitting[fieldKey];
                            const existingFb = existingFeedback[fieldKey];
                            const hasExistingFeedback = !!existingFb;

                            return (
                              <div
                                key={`${name}-${idx}`}
                                className="flex items-start justify-between rounded-md bg-background-secondary/60 px-3 py-2 border border-border/30"
                              >
                                <div className="min-w-[180px] pr-3">
                                  <BodySmall>
                                    <span className="font-medium">
                                      {stringToSentenceCase(name)}
                                    </span>
                                  </BodySmall>
                                  <BodySmall className="text-muted-foreground text-[11px] mt-0.5">
                                    {stringToSentenceCase(String(type))}
                                  </BodySmall>
                                </div>
                                <div className="flex-1 flex items-start gap-2">
                                  <div className="flex-1">
                                    {type === CustomFieldType.OBJECT ? (
                                      <ObjectFormatter config={value} keysToDisplay={[]} />
                                    ) : (
                                      <BodySmall className="break-words">
                                        {typeof value === 'boolean'
                                          ? value
                                            ? 'true'
                                            : 'false'
                                          : String(value)}
                                      </BodySmall>
                                    )}
                                  </div>
                                  <TooltipProvider>
                                    <div className="flex items-center gap-1 ml-2">
                                      <Tooltip>
                                        <TooltipTrigger asChild>
                                          <span className="inline-block">
                                            <Button
                                              variant="ghost"
                                              size="icon"
                                              onClick={() => handleThumbsUp(cf)}
                                              disabled={isSubmitting}
                                              className="w-4"
                                            >
                                              <ThumbsUp
                                                className={`h-4 w-4 ${hasExistingFeedback && existingFb.is_correct ? 'text-green-500' : ''}`}
                                              />
                                            </Button>
                                          </span>
                                        </TooltipTrigger>
                                        <TooltipContent side="top" className="px-3 py-1.5">
                                          {hasExistingFeedback && existingFb.is_correct
                                            ? 'Correct'
                                            : 'Correct value'}
                                        </TooltipContent>
                                      </Tooltip>
                                      <Tooltip>
                                        <TooltipTrigger asChild>
                                          <span className="inline-block">
                                            <Button
                                              variant="ghost"
                                              size="icon"
                                              onClick={() => handleThumbsDown(cf)}
                                              disabled={isSubmitting}
                                              className="w-4"
                                            >
                                              <ThumbsDown
                                                className={`h-4 w-4 ${hasExistingFeedback && !existingFb.is_correct ? 'text-red-500' : ''}`}
                                              />
                                            </Button>
                                          </span>
                                        </TooltipTrigger>
                                        <TooltipContent side="top" className="px-3 py-1.5">
                                          {hasExistingFeedback && !existingFb.is_correct
                                            ? 'Incorrect'
                                            : 'Incorrect value'}
                                        </TooltipContent>
                                      </Tooltip>
                                    </div>
                                  </TooltipProvider>
                                </div>
                              </div>
                            );
                          })}
                        </div>
                      </TextContainer>
                    )}
                </div>
              </ScrollArea>
            </TabsContent>

            <TabsContent value="configuration" className="mt-4 flex-1">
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

            {ticket.hallucination_beta?.result &&
              (isInGiga || ticket.hallucination_beta.severity === HallucinationSeverity.HIGH) && (
                <TabsContent value="hallucinations" className="mt-4 flex-1">
                  <ScrollArea className="pr-4" style={{ height: scrollAreaHeight.value }}>
                    <div className="flex flex-col gap-4">
                      <TextContainer variant="heading-6">
                        <Heading6>Hallucination Detection</Heading6>
                        <div
                          className={`mt-2 p-3 rounded-md ${
                            ticket.hallucination_beta.severity === HallucinationSeverity.HIGH
                              ? 'bg-destructive/10 border border-destructive/20'
                              : 'bg-amber-500/10 border border-amber-500/20'
                          }`}
                        >
                          {/* Type (only for High, since classification runs on High) */}
                          {ticket.hallucination_beta.severity === HallucinationSeverity.HIGH &&
                            ticket.hallucination_beta.type && (
                              <div className="mb-2">
                                <span className="font-semibold">Type: </span>
                                <span className="text-destructive">
                                  {ticket.hallucination_beta.type
                                    .replaceAll('_', ' ')
                                    .replace(/\b\w/g, (c) => c.toUpperCase())}
                                </span>
                              </div>
                            )}
                          {(ticket.hallucination_beta.severity === HallucinationSeverity.LOW ||
                            ticket.hallucination_beta.severity === HallucinationSeverity.NONE) && (
                            <div className="mb-2">
                              <span className="font-semibold">Severity: </span>
                              <span className="text-amber-500">
                                {ticket.hallucination_beta.severity}
                              </span>
                            </div>
                          )}
                          {ticket.hallucination_beta.reasoning && (
                            <div>
                              <span className="font-semibold">Reasoning:</span>
                              <p className="mt-1 text-sm">{ticket.hallucination_beta.reasoning}</p>
                            </div>
                          )}
                        </div>
                      </TextContainer>
                    </div>
                  </ScrollArea>
                </TabsContent>
              )}
          </Tabs>
        </div>
      </div>

      {/* QA Ticket Creation Dialog */}
      <CreateQATicketDialog
        isOpen={isQADialogOpen}
        onClose={() => setIsQADialogOpen(false)}
        onSubmit={handleQADialogSubmit}
        isLoading={isCreatingQA}
        agent_id={ticket?.agent_id || ''}
        ticket_id={ticket?.conversation_id || ''}
        ticket_medium={TicketMedium.CHAT}
      />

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

      {/* Custom Field Feedback Dialog */}
      <Dialog open={feedbackDialogOpen} onOpenChange={setFeedbackDialogOpen}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>Provide Feedback</DialogTitle>
            <DialogDescription>
              Help us improve by explaining why this custom field value is incorrect.
            </DialogDescription>
          </DialogHeader>
          <div className="py-4">
            <Textarea
              placeholder="Explain what's wrong with this value..."
              value={feedbackReason}
              onChange={(e) => setFeedbackReason(e.target.value)}
              rows={4}
              className="resize-none"
            />
          </div>
          <DialogFooter>
            <Button
              variant="outline"
              onClick={() => {
                setFeedbackDialogOpen(false);
                setSelectedCustomField(null);
                setFeedbackReason('');
              }}
            >
              Cancel
            </Button>
            <Button
              onClick={onDialogSubmit}
              disabled={!feedbackReason.trim() || !selectedCustomField}
            >
              Submit
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </>
  );
};

const TagsRow = ({
  session_analysis,
  intent,
  environment,
  chat_tags,
  experiment_name,
  traffic_percentage,
  reason,
}: {
  session_analysis: any;
  intent?: string;
  environment?: string;
  chat_tags?: string[];
  experiment_name?: string;
  traffic_percentage?: number;
  reason?: string | null;
}) => {
  const tagsToDisplay: string[] = session_analysis?.tags || [];

  return (
    <span
      className="w-[550px] overflow-x-auto"
      style={{
        msOverflowStyle: 'none',
        scrollbarWidth: 'none',
      }}
    >
      {/* Hide scrollbar */}
      <style jsx>{`
        span::-webkit-scrollbar {
          display: none;
        }
      `}</style>

      {/* Tags Row */}
      <div className="flex gap-3 flex-nowrap min-w-max">
        {experiment_name && (
          <div className="items-center rounded-full pl-2 pr-3 py-1 text-xs bg-blue-500/30 flex gap-1.5 font-medium shadow-sm">
            <TestTube className="h-3 w-3" />
            {experiment_name} {traffic_percentage ? `(${traffic_percentage}% traffic)` : ''}
          </div>
        )}

        {session_analysis?.resolution_status && (
          <ResolutionStatusBadge
            session_analysis={session_analysis}
            ticketMedium={TicketMedium.CHAT}
            transferReason={reason}
          />
        )}

        {environment && environment !== 'prod' && (
          <div
            className={`items-center rounded-full pl-2 pr-3 py-1 text-xs flex gap-1.5 font-medium shadow-sm border border-border/50 ${
              environment === 'dev' ? 'bg-yellow-500/30' : 'bg-background-secondary/60'
            }`}
          >
            {environment === 'dev' ? 'Development' : stringToSentenceCase(environment)}
          </div>
        )}

        {intent?.trim() !== '' && (
          <div
            key={`${intent}`}
            className="items-center rounded-full px-3 py-1 text-xs bg-background-secondary/60 flex gap-1.5 font-medium shadow-sm border border-border/50"
          >
            <Target className="h-3 w-3" />
            {stringToSentenceCase(intent)}
          </div>
        )}

        {chat_tags?.map((tag, index) => (
          <div
            key={`chat-tag-${tag}-${index}`}
            className="items-center rounded-full px-3 py-1 text-xs bg-blue-500/30 flex gap-1.5 font-medium shadow-sm"
          >
            <Tag className="h-3 w-3" />
            {stringToSentenceCase(tag)}
          </div>
        ))}

        {tagsToDisplay?.map((tag, index) => (
          <div
            key={`session-tag-${tag}-${index}`}
            className="items-center rounded-full px-3 py-1 text-xs bg-background-secondary/60 flex gap-1.5 font-medium shadow-sm border border-border/50"
          >
            <Tag className="h-3 w-3" />
            {stringToSentenceCase(tag)}
          </div>
        ))}
      </div>
    </span>
  );
};

interface SummaryTabsProps {
  generalSummary: string;
  transferSummary?: string;
  isInGiga: boolean;
  isSummaryExpanded: boolean;
  setIsSummaryExpanded: (expanded: boolean) => void;
}

const SummaryTabs = ({
  generalSummary,
  transferSummary,
  isInGiga,
  isSummaryExpanded,
  setIsSummaryExpanded,
}: SummaryTabsProps) => {
  // Only show transfer tab if user is in Giga and a transfer summary exists
  const showTransferTab = isInGiga && transferSummary && transferSummary.trim().length > 0;
  const [activeTab, setActiveTab] = useState('general');

  return (
    <div>
      <div className="flex items-center justify-between w-full">
        <Tabs value={activeTab} onValueChange={setActiveTab} className="w-full">
          <div className="flex items-center justify-between">
            <TabsList className="flex justify-start bg-transparent p-0 rounded-none border-none">
              {/* General summary tab - always visible */}
              <TabsTrigger
                value="general"
                className="mr-5 text-primary transition-colors data-[state=active]:text-primary data-[state=active]:font-normal data-[state=active]:cursor-default data-[state=inactive]:text-secondary data-[state=inactive]:cursor-pointer bg-transparent p-0 shadow-none data-[state=active]:shadow-none rounded-none border-none"
              >
                <Heading6 className="hover:text-primary">General summary</Heading6>
              </TabsTrigger>

              {/* Transfer summary tab - conditionally rendered */}
              {showTransferTab && (
                <TabsTrigger
                  value="transfer"
                  className="text-secondary transition-colors data-[state=active]:text-primary data-[state=active]:cursor-default data-[state=inactive]:cursor-pointer bg-transparent p-0 shadow-none data-[state=active]:shadow-none rounded-none border-none"
                >
                  <Heading6 className="hover:text-primary">Transfer summary</Heading6>
                </TabsTrigger>
              )}
            </TabsList>
            <Button
              variant="ghost"
              size="icon"
              onClick={() => setIsSummaryExpanded(!isSummaryExpanded)}
              className="h-6 w-6"
            >
              <ChevronRight
                className={`h-4 w-4 transition-transform duration-200 ${
                  isSummaryExpanded ? 'rotate-90' : ''
                }`}
              />
            </Button>
          </div>

          {isSummaryExpanded && (
            <>
              {/* Tab content - General summary */}
              <TabsContent value="general" className="pt-1 mt-0">
                <BodySmall className="min-h-[2rem] transition-opacity duration-200">
                  {generalSummary}
                </BodySmall>
              </TabsContent>

              {/* Tab content - Transfer summary */}
              {showTransferTab && (
                <TabsContent value="transfer" className="pt-1 mt-0">
                  <BodySmall className="min-h-[2rem] transition-opacity duration-200">
                    {transferSummary || 'No transfer summary available.'}
                  </BodySmall>
                </TabsContent>
              )}
            </>
          )}
        </Tabs>
      </div>
    </div>
  );
};
