'use client';

// Internal Services and Utils
import { formatDuration } from '@/app/(dashboard)/utils';
// Internal Components
import { ScrollArea } from '@/components/ui/scroll-area';
import { Skeleton } from '@/components/ui/skeleton';
import { SheetHeader, SheetTitle, SheetDescription } from '@/components/ui/sheet';
import { MessageList } from '@/app/(dashboard)/agents/detail/components/side-windows/voice-chat/components/message-list';
// External Libraries
import { format } from 'date-fns';
import {
  Phone,
  Clock,
  ArrowRight,
  Computer,
  Copy,
  User,
  IdCard,
  FileText,
  FileAudioIcon,
  Tag,
  TestTube,
  ChevronRight,
  Target,
  Repeat,
  ClipboardCheck,
  Route,
  CheckCircle,
  XCircle,
  HelpCircle,
  MessageSquare,
  ExternalLink,
  ThumbsUp,
  ThumbsDown,
  Star,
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
import { Badge } from '@/components/ui/badge';
import React, { useState, useRef, useEffect, useMemo, useContext, useCallback } from 'react';
import { useScrollAreaHeight } from './utils';
import { useAtomValue, useSetAtom, WritableAtom, useAtom } from 'jotai';
import { activeOrgTokenAtom, orgConfigsAtom } from '@/jotai/auth';
import {
  useVoiceRecordingPresignedURL,
  useLazyVoiceRecordingPresignedURL,
  useVoiceTicketHistory,
  useTicketSheetData,
} from '@/app/(dashboard)/tickets/page.state';
import ObjectFormatter from '@/components/configs/objectFormatter';
import { SentimentChip } from '@/components/chips/SentimentChip';
import { formatPhoneNumber } from '@/lib/formatters/formatPhoneNumber';
import { BodySmall, Heading5, Heading6 } from '@/components/typography/brand';
import { WithIcon } from '@/components/typography/brand/Icon';
import { TextContainer } from '@/components/containers/TextContainer';
import { stringToSentenceCase } from '@/lib/strings/stringToSentenceCase';
import useIsUserInGiga from '@/hooks/auth/useIsGigaEmployee';
import { toast } from 'sonner';
import {
  submitCustomFieldFeedback,
  getFeedbackByTicket,
  CustomFieldFeedbackResponse,
} from '@/app/(dashboard)/custom_fields/actions';
import { deleteDocument } from '@/app/(dashboard)/mobile_numbers/actions';
import { useTickets } from '@/app/(dashboard)/tickets/page.state';
import {
  HallucinationSeverity,
  TicketMedium,
  VoiceTicket,
  SessionAnalysis,
  HistoryTicket,
  isVoiceTicket,
  DWRData,
  DWRResult,
  DWRCaptureMethod,
  TicketCustomField,
} from '@/app/(dashboard)/tickets/types';
import DeleteButton from '../delete-button';
import { addTestCase } from '@/app/(dashboard)/tickets/actions';
import { createQATicket } from '@/app/(dashboard)/qa/actions';
import { ResolutionStatusBadge } from '@/components/chips/ResolutionChip';
import { VoiceTicketHistory } from './voice-ticket-history';
import { OutboundTranscriptTab } from './OutboundTranscriptTab';
import { CreateQATicketDialog } from '@/app/(dashboard)/qa/components/create-qa-ticket-dialog';
import { MessageRole } from '@/app/(dashboard)/agents/types';
import { APP_ROUTES } from '@/app/routes';
import { CustomFieldType } from '@/app/(dashboard)/custom_fields/types';
import TestCaseDialog from '@/app/(dashboard)/agents/detail/components/sidebar/evaluation/components/test-case-dialog';
import { convertTicketToTestCase } from './utils';
import { useCreateTestCaseHandler } from './hooks';
import { getAgent } from '@/app/(dashboard)/agents/actions';
import { Agent } from '@/app/(dashboard)/agents/types';
import { useSearchParams } from 'next/navigation';
import { PlayerControlsProvider } from '@/components/media/audio/PlayerControls';
import {
  isAutoplayAtom,
  loadTrackAtom,
  useUpdateVoiceTicketsFromQuery,
  voiceTicketsAtom,
  seekAtom,
  togglePlayPauseAtom,
  audioInstanceAtom,
  isPlayingAtom,
} from '@/lib/audioAtoms';
import { selectedTicketIndexAtom } from '@/jotai/tickets';
import { VoiceTicketPlayer } from './voice-ticket-player';

interface VoiceTicketSheetProps {
  ticketAtom: WritableAtom<VoiceTicket | null, [VoiceTicket | null], void>;
}

// export function VoiceTicketSheet({ initialTimestamp = null }: VoiceTicketSheetProps) {
export const VoiceTicketSheet = ({ ticketAtom }: VoiceTicketSheetProps) => {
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
  const headerRef = useRef<HTMLDivElement>(null);
  const tabsHeaderRef = useRef<HTMLDivElement>(null);
  const containerRef = useRef<HTMLDivElement>(null);
  const tabsListRef = useRef<HTMLDivElement>(null);

  const accessToken = useAtomValue(activeOrgTokenAtom);
  const orgConfigs = useAtomValue(orgConfigsAtom);
  const setTrack = useSetAtom(loadTrackAtom);
  const isAutoPlay = useAtomValue(isAutoplayAtom);
  const setSeek = useSetAtom(seekAtom);
  const togglePlayPause = useSetAtom(togglePlayPauseAtom);
  const [audioInstance] = useAtom(audioInstanceAtom);
  const setIsPlaying = useSetAtom(isPlayingAtom);

  const { data: tickets, refetch } = useTickets();
  useUpdateVoiceTicketsFromQuery(tickets);
  const ticketFromAtom = useAtomValue(ticketAtom) as VoiceTicket | null;
  const setSelectedTicket = useSetAtom(ticketAtom);
  const selectedTicketIndex = useAtomValue(selectedTicketIndexAtom);
  const isInGiga = useIsUserInGiga();

  const { ticket, isLoadingFullDetails } = useTicketSheetData<VoiceTicket>({
    ticketId: ticketFromAtom?.call_id || null,
    ticketMedium: TicketMedium.VOICE,
    ticketFromAtom,
    hasMessages: !!ticketFromAtom?.messages?.length,
  });
  const { data, isLoading } = useVoiceRecordingPresignedURL({ selectedTicket: ticket! });
  const { mutateAsync: fetchPresignedURL } = useLazyVoiceRecordingPresignedURL();
  const { data: historyData, isFetching: isHistoryFetching } = useVoiceTicketHistory({
    fromNumber: ticket?.from_number || null,
    currentCallId: ticket?.call_id || null,
    anchorCreatedAt: ticket?.created_at || null,
  });
  const latestAutoplayCallIdRef = useRef<string | null>(null);

  useEffect(() => {
    latestAutoplayCallIdRef.current = ticket?.call_id ?? null;
    if (!isAutoPlay) return;
    if (!ticket?.recording_url) return;
    if (selectedTicketIndex === null || selectedTicketIndex === undefined) return;

    const currentCallId = ticket.call_id;

    const loadAutoplayTrack = async () => {
      try {
        const { presigned_url } = await fetchPresignedURL(ticket.recording_url);
        if (latestAutoplayCallIdRef.current !== currentCallId) return;
        if (!presigned_url) return;

        setTrack({
          url: presigned_url,
          id: currentCallId,
          index: selectedTicketIndex,
          isPlaying: true,
        });
      } catch (error) {
        console.error('Error loading autoplay track:', error);
      }
    };

    loadAutoplayTrack();
  }, [
    isAutoPlay,
    ticket?.call_id,
    ticket?.recording_url,
    selectedTicketIndex,
    setTrack,
    fetchPresignedURL,
  ]);

  // Handle timestamp clicks in the message list
  const handleTimeClick = async (timeMs: number) => {
    try {
      // First, ensure the current track is loaded and playing
      if (selectedTicketIndex !== null && data?.presigned_url && ticket) {
        // Load the track if it's not already loaded
        await setTrack({
          url: data.presigned_url,
          id: ticket.call_id,
          index: selectedTicketIndex,
          isPlaying: true,
        });
      }

      // Convert milliseconds to seconds and seek to that time
      const timeInSeconds = timeMs / 1000;

      // Use the audio instance directly for more reliable seeking
      if (audioInstance) {
        audioInstance.currentTime = timeInSeconds;
        // Start playing if not already playing
        if (audioInstance.paused) {
          await audioInstance.play();
          setIsPlaying(true); // Update the UI state to show it's playing
        }
      } else {
        // Fallback to using the atoms
        await setSeek(timeInSeconds);
        togglePlayPause();
      }
    } catch (error) {
      console.error('Error handling time click:', error);
    }
  };

  const journeyTickets: HistoryTicket[] = useMemo(() => {
    if (isHistoryFetching) {
      return [];
    }

    const list: HistoryTicket[] = [...(historyData?.tickets || [])];
    if (ticket) {
      list.push({
        call_id: ticket.call_id,
        created_at: ticket.created_at,
        duration_seconds: ticket.duration_seconds ?? undefined,
        reason: ticket.reason ?? undefined,
        ticket_type: undefined,
        summary: ticket.session_analysis?.summary ?? undefined,
        status: ticket.status,
        agent_name: ticket.agent_name ?? undefined,
        resolution_status: ticket.session_analysis?.resolution_status ?? undefined,
      });
    }
    // Sort newest first
    return list.sort((a, b) => b.created_at - a.created_at);
  }, [historyData?.tickets, ticket, isHistoryFetching]);
  const hasHistory =
    !isHistoryFetching && historyData?.tickets?.length ? historyData.tickets.length > 0 : false;
  const initialTimestampAppliedRef = useRef(false);

  const scrollAreaHeight = useScrollAreaHeight({
    contentRef,
    tabsHeaderRef,
    containerRef,
    isExpanded,
    isSummaryExpanded,
  });

  // Fetch existing feedback when ticket changes
  useEffect(() => {
    const loadExistingFeedback = async () => {
      if (!ticket || !accessToken) return;

      try {
        const feedbacks = await getFeedbackByTicket(accessToken, ticket.call_id);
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
        toast.error('Error loading existing feedback');
      }
    };

    loadExistingFeedback();
  }, [ticket?.call_id, accessToken]);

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

  // Handle audio time updates
  // const handleAudioTimeUpdate = (currentTimeMs: number) => {
  //   // Update URL with the timestamp
  //   const url = new URL(window.location.href);
  //   url.searchParams.set('recording_timestamp', currentTimeMs.toString());
  //   window.history.replaceState({}, '', url.toString());
  // };

  function handleDeleteDocument() {
    if (accessToken && ticket?.call_id) {
      deleteDocument(accessToken, ticket.call_id, TicketMedium.VOICE).then((success) => {
        if (success) {
          toast.success('Document deleted successfully');

          // Remove call_id query parameter from URL
          const url = new URL(window.location.href);
          url.searchParams.delete('call_id');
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

  // Custom field feedback handlers
  const submitFeedback = useCallback(
    async (customField: TicketCustomField, isCorrect: boolean, reason?: string) => {
      if (!ticket || !accessToken) {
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
          ticket.call_id,
          TicketMedium.VOICE,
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

  const handleCreateQATicket = async () => {
    if (!accessToken || !ticket?.call_id || !ticket?.agent_id) {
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
    if (!accessToken || !ticket?.call_id || !ticket?.agent_id) {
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

  if (!ticket || !('call_id' in ticket)) return null;

  const sentiment = ticket.session_analysis?.sentiment;

  // Add this function to check if details exist
  const hasDetails = () => {
    return !!(
      ticket?.reason ||
      (ticket?.call_tags && ticket?.call_tags?.length > 0) ||
      ticket?.geo_location?.lat ||
      (ticket?.error_details && ticket?.error_details !== '') ||
      (isInGiga && ticket?.session_analysis?.resolution_reasoning) ||
      ticket?.initialization_values ||
      ticket?.dwr
    );
  };

  const firstNonToolMessage = ticket?.messages?.find((m) => m.role !== MessageRole.TOOL);
  const variableStoreData = firstNonToolMessage?.variable_store ?? {};

  return (
    <div>
      <div className="flex flex-col h-full border-t pt-0" ref={containerRef}>
        <div className="px-4 flex flex-col h-full">
          <div ref={contentRef}>
            <div>
              <SheetHeader>
                <SheetTitle className="sr-only">
                  {(ticket.environment === 'human_agent'
                    ? 'Human agent'
                    : ticket.call_medium === 'phone'
                      ? 'Voice'
                      : 'Web') + ' call details'}
                </SheetTitle>
                <SheetDescription className="sr-only">
                  View and manage details for this{' '}
                  {ticket.call_medium === 'phone' ? 'voice' : 'web'} call, including transcript,
                  session analysis, and configuration.
                </SheetDescription>
                <TextContainer variant="heading-5" justify="between" direction="row">
                  <Heading5>
                    <WithIcon icon={<Phone />} iconSize="md">
                      {(ticket.environment === 'human_agent'
                        ? 'Human agent'
                        : ticket.call_medium === 'phone'
                          ? 'Voice'
                          : 'Web') + ' call details'}
                    </WithIcon>
                  </Heading5>
                  <TooltipProvider>
                    <div className="flex items-center">
                      {isInGiga && ticket.incorrect_interrupts > -1 && (
                        <div className="cursor-default px-2">
                          <BodySmall className="text-xs bg-sentiment-unhappy/10 text-sentiment-unhappy ring-sentiment-unhappy/40 px-2 py-1 rounded-md">
                            Interrupts: {ticket.incorrect_interrupts}
                          </BodySmall>
                        </div>
                      )}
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
                            className="w-4 mr-3 ml-1"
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
                  {ticket?.environment === 'human_agent'
                    ? 'Human agent'
                    : `${ticket?.agent_name ? ticket?.agent_name : 'Ticket agent'}${
                        ticket?.agent_version !== null && ticket?.agent_version !== undefined
                          ? ' v' + ticket.agent_version
                          : ' - Draft'
                      }`}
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

                    {ticket?.call_id && (
                      <WithIcon icon={<FileText />} className="ml-4">
                        <span>
                          Ticket ID: (
                          <span className="text-secondary">
                            {ticket?.call_id?.slice(0, 10)}
                            ...
                          </span>
                          )
                        </span>
                        <Button
                          variant="ghost"
                          size="icon"
                          onClick={() => handleCopyText(ticket?.call_id, 'Ticket ID')}
                          className="h-4 w-4 hover:bg-hover"
                        >
                          <Copy className="h-4 w-4" />
                        </Button>
                      </WithIcon>
                    )}
                  </BodySmall>

                  {/* Call Information */}
                  {ticket.from_number ? (
                    <BodySmall>
                      <WithIcon icon={ticket.call_medium === 'phone' ? <Phone /> : <Computer />}>
                        <span className="font-medium">{formatPhoneNumber(ticket.from_number)}</span>
                        <ArrowRight className="h-3 w-3 text-muted-foreground" />
                        <span className="font-medium">{formatPhoneNumber(ticket.to_number)}</span>
                        {ticket.transfer_to &&
                          !ticket?.initialization_values?.is_amazon_connect && (
                            <>
                              <ArrowRight className="h-3 w-3 text-muted-foreground" />
                              <span className="font-medium">
                                {formatPhoneNumber(ticket.transfer_to)}
                              </span>
                            </>
                          )}
                      </WithIcon>
                    </BodySmall>
                  ) : null}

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

                  {isLoading || data?.presigned_url ? (
                    <PlayerControlsProvider key={ticket.call_id}>
                      <VoiceTicketPlayer
                        callId={ticket?.call_id}
                        isLoading={isLoading}
                        duration={ticket.duration_seconds || 0}
                        setTrack={() => {
                          setTrack({
                            url: data?.presigned_url || '',
                            id: ticket.call_id,
                            index: selectedTicketIndex ?? 0,
                            isPlaying: true,
                          });
                        }}
                      />
                    </PlayerControlsProvider>
                  ) : ticket?.call_id ? (
                    <BodySmall>
                      <WithIcon icon={<FileAudioIcon />}>No recording available.</WithIcon>
                    </BodySmall>
                  ) : null}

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
                        ticket?.sub_intents ||
                        ticket?.initialization_values?.is_amazon_connect ||
                        ticket?.dwr) && (
                        <TagsRow
                          isTest={Boolean(
                            (orgConfigs?.is_amazon_connect ?? false) &&
                            (!ticket?.initialization_values?.is_amazon_connect ||
                              ticket?.initialization_values?.is_amazon_connect === 'false') &&
                            !ticket?.is_outbound,
                          )}
                          intent={ticket?.intent || ''}
                          sub_intents={ticket?.sub_intents || []}
                          session_analysis={ticket.session_analysis || {}}
                          repeat_session={ticket?.repeat_session ?? false}
                          environment={ticket?.environment}
                          dwr={ticket?.dwr}
                          csatEnabled={ticket?.agent_config?.dwr_config?.csat?.enabled === true}
                          csatScaleMax={ticket?.agent_config?.dwr_config?.csat?.scale_max}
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
            key={ticket.call_id}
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
                  className="relative data-[state=active]:text-primary data-[state=inactive]:text-secondary data-[state=active]:shadow-none data-[state=active]:bg-transparent rounded-none transition-colors w-max mr-6"
                >
                  Transcript
                </TabsTrigger>
                {Array.isArray(ticket?.linked_call_ids) &&
                  ticket.linked_call_ids.map((id, idx) => (
                    <TabsTrigger
                      key={`outbound-trigger-${id}-${idx}`}
                      value={`outbound-${idx}`}
                      className="relative data-[state=active]:text-primary data-[state=inactive]:text-secondary data-[state=active]:shadow-none data-[state=active]:bg-transparent rounded-none transition-colors w-max mr-6"
                    >
                      {`Outbound Transcript${idx > 0 ? ` +${idx}` : ''}`}
                    </TabsTrigger>
                  ))}

                {ticket?.human_transcript && (
                  <TabsTrigger
                    value="human_transcript"
                    className="relative data-[state=active]:text-primary data-[state=inactive]:text-secondary data-[state=active]:shadow-none data-[state=active]:bg-transparent rounded-none transition-colors w-max mr-6"
                  >
                    Human Transcript
                  </TabsTrigger>
                )}

                {hasDetails() && (
                  <TabsTrigger
                    value="details"
                    className="relative data-[state=active]:text-primary data-[state=inactive]:text-secondary data-[state=active]:shadow-none data-[state=active]:bg-transparent rounded-none transition-colors w-max mr-6"
                  >
                    Details
                  </TabsTrigger>
                )}

                {ticket.hallucination_beta?.result &&
                  (isInGiga ||
                    ticket.hallucination_beta.severity === HallucinationSeverity.HIGH) && (
                    <TabsTrigger
                      value="hallucinations"
                      className="relative data-[state=active]:text-primary data-[state=inactive]:text-secondary data-[state=active]:shadow-none data-[state=active]:bg-transparent rounded-none transition-colors w-max mr-6"
                    >
                      Hallucinations
                    </TabsTrigger>
                  )}

                {ticket?.call_quality_metrics && (
                  <TabsTrigger
                    value="latency"
                    className="relative data-[state=active]:text-primary data-[state=inactive]:text-secondary data-[state=active]:shadow-none data-[state=active]:bg-transparent rounded-none transition-colors w-max mr-6"
                  >
                    {isInGiga ? 'Latencies' : 'Latency'}
                  </TabsTrigger>
                )}

                {hasHistory && (
                  <TabsTrigger
                    value="journey"
                    className="relative data-[state=active]:text-primary data-[state=inactive]:text-secondary data-[state=active]:shadow-none data-[state=active]:bg-transparent rounded-none transition-colors w-max mr-6"
                  >
                    Journey
                  </TabsTrigger>
                )}

                <TabsTrigger
                  value="configuration"
                  className="relative data-[state=active]:text-primary data-[state=inactive]:text-gray-400 data-[state=active]:shadow-none data-[state=active]:bg-transparent rounded-none transition-colors w-max"
                >
                  Configuration
                </TabsTrigger>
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
              <ScrollArea
                className="pr-4"
                style={{ height: scrollAreaHeight.value }}
                scrollHideDelay={0}
                type="never"
              >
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
                    key={ticket.call_id}
                    messages={ticket.messages.map((message) => ({
                      ...message,
                      tool_calls: message.tool_calls || [],
                    }))}
                    isShowTimestamp={true}
                    isEnableTranslations={true}
                    onTimeClick={handleTimeClick}
                    ticketId={ticket.call_id}
                    ticketMedium="voice"
                  />
                ) : (
                  <p className="text-sm text-muted-foreground">
                    No conversation history available.
                  </p>
                )}
                <div className="h-8" />
              </ScrollArea>
            </TabsContent>

            {Array.isArray(ticket?.linked_call_ids) &&
              ticket.linked_call_ids.map((id, idx) => (
                <TabsContent
                  key={`outbound-content-${id}-${idx}`}
                  value={`outbound-${idx}`}
                  className="mt-4 flex-1"
                >
                  <ScrollArea
                    className="pr-4"
                    style={{ height: scrollAreaHeight.value }}
                    scrollHideDelay={0}
                    type="never"
                  >
                    <OutboundTranscriptTab callId={id} />
                    <div className="h-8" />
                  </ScrollArea>
                </TabsContent>
              ))}

            {ticket?.human_transcript && (
              <TabsContent value="human_transcript" className="mt-4 flex-1 ">
                <ScrollArea
                  className="pr-4"
                  style={{ height: scrollAreaHeight.value }}
                  scrollHideDelay={0}
                  type="never"
                >
                  <div className="whitespace-pre-wrap text-sm">{ticket.human_transcript}</div>
                  <div className="h-8" />
                </ScrollArea>
              </TabsContent>
            )}

            <TabsContent value="details" className="mt-4 flex-1 ">
              <ScrollArea className="pr-4" style={{ height: scrollAreaHeight.value }}>
                <div className="flex flex-col gap-4 pb-16">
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

                  {/* DWR (Did We Resolve) / CSAT Survey Section - determine mode from agent config */}
                  {ticket?.dwr && (
                    <TextContainer variant="heading-6">
                      <Heading6>
                        {ticket.agent_config?.dwr_config?.csat?.enabled
                          ? 'CSAT Survey'
                          : 'Did We Resolve (DWR)'}
                      </Heading6>
                      <div className="space-y-2">
                        {ticket.agent_config?.dwr_config?.csat?.enabled ? (
                          // CSAT Mode Display
                          ticket.dwr.csat_score != null ? (
                            <BodySmall>
                              <span className="font-medium">Score: </span>
                              <span className="inline-flex items-center gap-1">
                                <Star className="h-3.5 w-3.5 text-yellow-500 fill-yellow-500" />
                                <span className="font-semibold">{ticket.dwr.csat_score}</span>
                                <span className="text-muted-foreground">
                                  / {ticket.agent_config?.dwr_config?.csat?.scale_max ?? 5}
                                </span>
                              </span>
                            </BodySmall>
                          ) : (
                            <BodySmall>
                              <span className="font-medium">Score: </span>
                              <span className="text-muted-foreground">Not collected</span>
                            </BodySmall>
                          )
                        ) : (
                          // DWR Result Display
                          <BodySmall>
                            <span className="font-medium">Result: </span>
                            {ticket.dwr.result ? (
                              <span
                                className={`inline-flex items-center gap-1 ${
                                  ticket.dwr.result === DWRResult.YES
                                    ? 'text-green-600'
                                    : ticket.dwr.result === DWRResult.NO
                                      ? 'text-red-600'
                                      : 'text-yellow-600'
                                }`}
                              >
                                {ticket.dwr.result === DWRResult.YES ? (
                                  <CheckCircle className="h-3 w-3" />
                                ) : ticket.dwr.result === DWRResult.NO ? (
                                  <XCircle className="h-3 w-3" />
                                ) : (
                                  <HelpCircle className="h-3 w-3" />
                                )}
                                {ticket.dwr.result === DWRResult.YES
                                  ? 'Resolved'
                                  : ticket.dwr.result === DWRResult.NO
                                    ? 'Unresolved'
                                    : 'Unclear'}
                              </span>
                            ) : (
                              <span className="text-muted-foreground">Not collected</span>
                            )}
                          </BodySmall>
                        )}

                        <BodySmall>
                          <span className="font-medium">Capture Method: </span>
                          <span className="inline-flex items-center gap-1">
                            {ticket.dwr.capture_method === 'voice' ? (
                              <Phone className="h-3 w-3" />
                            ) : (
                              <MessageSquare className="h-3 w-3" />
                            )}
                            {stringToSentenceCase(ticket.dwr.capture_method)}
                          </span>
                        </BodySmall>

                        {ticket.dwr.feedback && (
                          <BodySmall>
                            <span className="font-medium">Feedback: </span>
                            <span className="text-secondary">{ticket.dwr.feedback}</span>
                          </BodySmall>
                        )}
                      </div>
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
                                className="flex items-center gap-2 text-sm rounded-md bg-theme-purple-500/10 dark:bg-theme-purple-500/20 border border-theme-purple-500/30 dark:border-theme-purple-500/40 px-3 py-2 flex-wrap"
                              >
                                <span className="text-theme-purple-500 dark:text-theme-purple-400 font-medium">
                                  {msg.injected_scenario_ids.length === 1
                                    ? 'Scenario'
                                    : 'Scenarios'}
                                </span>
                                {msg.injected_scenario_ids.map((id, i) => (
                                  <Badge
                                    key={i}
                                    variant="outline"
                                    className="text-xs bg-theme-purple-500/20 dark:bg-theme-purple-500/30 border border-theme-purple-500/30 dark:border-theme-purple-500/40 text-theme-purple-500 dark:text-theme-purple-400"
                                  >
                                    {id}
                                  </Badge>
                                ))}
                                <span className="text-theme-purple-500/70 dark:text-theme-purple-400/70 text-xs">
                                  injected on turn {idx}
                                </span>
                              </div>
                            );
                          })}
                        </div>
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
                  {ticket?.call_tags && ticket?.call_tags?.length > 0 && (
                    <TextContainer variant="heading-6">
                      <Heading6>Tags</Heading6>
                      <BodySmall>
                        {ticket.call_tags.map((tag) => stringToSentenceCase(tag)).join(', ')}
                      </BodySmall>
                    </TextContainer>
                  )}

                  {/* Parent Call Section */}
                  {ticket?.parent_call_id && (
                    <TextContainer variant="heading-6">
                      <Heading6>Parent Call</Heading6>
                      <BodySmall>
                        <div className="flex items-center gap-2">
                          <WithIcon icon={<FileText />}>
                            <span>
                              Parent Call ID: (
                              <span className="text-secondary">
                                {ticket.parent_call_id.length > 10
                                  ? `${ticket.parent_call_id.slice(0, 10)}...`
                                  : ticket.parent_call_id}
                              </span>
                              )
                            </span>
                          </WithIcon>
                          <Button
                            variant="ghost"
                            size="icon"
                            onClick={() => handleCopyText(ticket.parent_call_id!, 'Parent Call ID')}
                            className="h-4 w-4 hover:bg-hover"
                          >
                            <Copy className="h-4 w-4" />
                          </Button>
                          <Button
                            variant="ghost"
                            size="icon"
                            onClick={() => {
                              const href = `${APP_ROUTES.TICKETS.ROOT}?call_id=${encodeURIComponent(ticket.parent_call_id!)}`;
                              window.open(href, '_blank');
                            }}
                            className="h-4 w-4 hover:bg-hover"
                          >
                            <ExternalLink className="h-4 w-4" />
                          </Button>
                        </div>
                      </BodySmall>
                    </TextContainer>
                  )}

                  {/* Location Section */}
                  {ticket?.geo_location?.lat && (
                    <TextContainer variant="heading-6">
                      <Heading6>Location</Heading6>
                      <BodySmall>
                        <span className="font-medium">
                          {`${ticket?.geo_location?.lat?.toFixed(4)}, ${ticket?.geo_location?.lng?.toFixed(4)}`}
                        </span>
                      </BodySmall>
                    </TextContainer>
                  )}

                  {/* Error Details Section */}
                  {ticket?.error_details !== '' && (
                    <TextContainer variant="heading-6">
                      <Heading6>Error Details</Heading6>
                      <BodySmall>{stringToSentenceCase(ticket.error_details)}</BodySmall>
                    </TextContainer>
                  )}

                  {/* Initialization Values Section */}
                  {(ticket?.initialization_values || Object.keys(variableStoreData).length > 0) && (
                    <TextContainer variant="heading-6">
                      <Heading6>Initialization Values</Heading6>
                      <div>
                        <ObjectFormatter
                          config={{
                            ...(ticket?.initialization_values || {}),
                            ...variableStoreData,
                          }}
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
                                        <TooltipContent side="top" className="px-3 py-1.5 max-w-xs">
                                          {hasExistingFeedback && !existingFb.is_correct
                                            ? existingFb.reason
                                              ? `Reason: ${existingFb.reason.length > 100 ? existingFb.reason.substring(0, 100) + '...' : existingFb.reason}`
                                              : 'Incorrect'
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

            {ticket?.call_quality_metrics && (
              <TabsContent value="latency" className="h-full overflow-hidden ">
                <ScrollArea className="pr-6" style={{ height: scrollAreaHeight.value }}>
                  <div className="flex flex-col gap-4 pb-4 pt-4">
                    {/* Customer-facing latency - shown to everyone */}
                    <TextContainer variant="heading-6">
                      <Heading6>Latency</Heading6>
                      <div className="mt-2 space-y-1 text-sm">
                        {ticket.call_quality_metrics.llm && ticket.call_quality_metrics.tts ? (
                          <>
                            <p>
                              Average:{' '}
                              {(
                                (ticket.call_quality_metrics.llm?.avg_ttft || 0) +
                                (ticket.call_quality_metrics.tts?.avg_ttfb || 0)
                              ).toFixed(2)}{' '}
                              s
                            </p>
                            <p>
                              p95:{' '}
                              {(
                                (ticket.call_quality_metrics.llm?.p95_ttft || 0) +
                                (ticket.call_quality_metrics.tts?.p95_ttfb || 0)
                              ).toFixed(2)}{' '}
                              s
                            </p>
                          </>
                        ) : (
                          <p className="text-muted-foreground">
                            Not enough data to compute. Requires TTFT (LLM) and TTFB (TTS).
                          </p>
                        )}
                      </div>
                    </TextContainer>

                    {/* Internal breakdown - only shown to GigaML employees */}
                    {isInGiga && (
                      <>
                        <div className="flex items-center gap-2">
                          <div className="h-px flex-1 bg-border" />
                          <span className="text-xs text-muted-foreground">Internal</span>
                          <div className="h-px flex-1 bg-border" />
                        </div>
                        {ticket.call_quality_metrics.llm && (
                          <TextContainer variant="heading-6">
                            <Heading6>LLM (TTFT)</Heading6>
                            <div className="mt-2 space-y-1 text-sm">
                              <p>
                                Average: {ticket.call_quality_metrics.llm?.avg_ttft?.toFixed(2)} s
                              </p>
                              <p>p95: {ticket.call_quality_metrics.llm?.p95_ttft?.toFixed(2)} s</p>
                            </div>
                          </TextContainer>
                        )}
                        {ticket.call_quality_metrics.tts && (
                          <TextContainer variant="heading-6">
                            <Heading6>TTS (TTFB)</Heading6>
                            <div className="mt-2 space-y-1 text-sm">
                              <p>
                                Average: {ticket.call_quality_metrics.tts?.avg_ttfb?.toFixed(2)} s
                              </p>
                              <p>p95: {ticket.call_quality_metrics.tts?.p95_ttfb?.toFixed(2)} s</p>
                            </div>
                          </TextContainer>
                        )}
                        {ticket.call_quality_metrics.e2e && (
                          <TextContainer variant="heading-6">
                            <Heading6>End-to-End (EOU → Audio)</Heading6>
                            <div className="mt-2 space-y-1 text-sm">
                              <p>
                                Average: {ticket.call_quality_metrics.e2e?.avg_e2e?.toFixed(2)} s
                              </p>
                              <p>p95: {ticket.call_quality_metrics.e2e?.p95_e2e?.toFixed(2)} s</p>
                            </div>
                          </TextContainer>
                        )}
                      </>
                    )}
                  </div>
                </ScrollArea>
              </TabsContent>
            )}

            {hasHistory && (
              <TabsContent value="journey" className="mt-4 flex-1 ">
                <VoiceTicketHistory
                  tickets={journeyTickets}
                  currentCallId={ticket?.call_id}
                  isLoading={isHistoryFetching}
                  height={scrollAreaHeight.value}
                  onSelect={(callId) => {
                    // Preserve current query parameters while injecting the selected call_id
                    const url = new URL(window.location.href);
                    url.searchParams.set('call_id', callId);
                    const newTabUrl = `${url.pathname}?${url.searchParams.toString()}`;
                    window.open(`${window.location.origin}${newTabUrl}`, '_blank');
                  }}
                />
              </TabsContent>
            )}

            <TabsContent value="configuration" className="mt-4 flex-1 ">
              <ScrollArea className="pr-4" style={{ height: scrollAreaHeight.value }}>
                {/* Agent Configuration */}
                {ticket.agent_config && (
                  <div className="px-3 pb-4">
                    <ObjectFormatter config={ticket.agent_config} keysToDisplay={[]} />
                  </div>
                )}
              </ScrollArea>
            </TabsContent>

            {ticket.hallucination_beta?.result &&
              (isInGiga || ticket.hallucination_beta.severity === HallucinationSeverity.HIGH) && (
                <TabsContent value="hallucinations" className="mt-4 flex-1 ">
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
        agent_id={ticket?.agent_id}
        ticket_id={ticket?.call_id}
        ticket_medium={TicketMedium.VOICE}
      />

      {/* Test Case Creation Dialog */}
      {ticket && testCaseAgent && (
        <TestCaseDialog
          key={ticket.call_id}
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
            <Button variant="ghost" onClick={() => setFeedbackDialogOpen(false)}>
              Cancel
            </Button>
            <Button onClick={onDialogSubmit} disabled={!feedbackReason.trim()}>
              Submit Feedback
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </div>
  );
};

const TagsRow = ({
  intent,
  session_analysis,
  isTest,
  repeat_session,
  environment,
  sub_intents,
  dwr,
  csatEnabled,
  csatScaleMax,
  reason,
}: {
  intent: string;
  session_analysis: SessionAnalysis;
  isTest: boolean;
  repeat_session: boolean;
  environment?: string;
  sub_intents?: string[];
  dwr?: DWRData;
  csatEnabled?: boolean;
  csatScaleMax?: number;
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
        {isTest && (
          <div className="items-center rounded-full pl-2 pr-3 py-1 text-xs bg-blue-500/30 flex gap-1.5 font-medium shadow-sm">
            <TestTube className="h-3 w-3" />
            Test call
          </div>
        )}

        {session_analysis?.resolution_status && (
          <ResolutionStatusBadge
            session_analysis={session_analysis}
            ticketMedium={TicketMedium.VOICE}
            transferReason={reason}
          />
        )}

        {/* DWR / CSAT Tags - determine mode from agent config, not data presence */}
        {csatEnabled ? (
          // CSAT Mode Badge
          dwr?.csat_score != null ? (
            <div className="items-center rounded-full pl-2 pr-3 py-1 text-xs bg-yellow-500/30 flex gap-1.5 font-medium shadow-sm">
              <Star className="h-3 w-3 fill-current" />
              {`CSAT: ${dwr.csat_score} / ${csatScaleMax ?? 5}`}
            </div>
          ) : (
            dwr && (
              <div className="items-center rounded-full pl-2 pr-3 py-1 text-xs bg-background-secondary/60 flex gap-1.5 font-medium shadow-sm border border-border/50">
                <Star className="h-3 w-3" />
                CSAT: Not collected
              </div>
            )
          )
        ) : (
          dwr?.result && (
            // DWR Result Badge
            <div
              className={`items-center rounded-full pl-2 pr-3 py-1 text-xs flex gap-1.5 font-medium shadow-sm ${
                dwr.result === DWRResult.YES
                  ? 'bg-green-500/30'
                  : dwr.result === DWRResult.NO
                    ? 'bg-red-500/30'
                    : 'bg-yellow-500/30'
              }`}
            >
              {dwr.result === DWRResult.YES ? (
                <CheckCircle className="h-3 w-3" />
              ) : dwr.result === DWRResult.NO ? (
                <XCircle className="h-3 w-3" />
              ) : (
                <HelpCircle className="h-3 w-3" />
              )}
              {`DWR: ${dwr.result === DWRResult.YES ? 'Resolved' : dwr.result === DWRResult.NO ? 'Unresolved' : 'Unclear'}`}
            </div>
          )
        )}

        {dwr?.capture_method && (
          <div className="items-center rounded-full pl-2 pr-3 py-1 text-xs bg-blue-500/30 flex gap-1.5 font-medium shadow-sm">
            {dwr.capture_method === DWRCaptureMethod.VOICE ? (
              <Phone className="h-3 w-3" />
            ) : (
              <MessageSquare className="h-3 w-3" />
            )}
            {stringToSentenceCase(dwr.capture_method)} capture
          </div>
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

        {!isTest && repeat_session && (
          <div className="items-center rounded-full pl-2 pr-3 py-1 text-xs bg-yellow-500/50 flex gap-1.5 font-medium shadow-sm">
            <Repeat className="h-3 w-3" />
            Repeat session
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

        {sub_intents?.map((sub_intent, index) => (
          <div
            key={`${sub_intent}-${index}`}
            className="items-center rounded-full px-3 py-1 text-xs bg-background-secondary/60 flex gap-1.5 font-medium shadow-sm border border-border/50"
          >
            <Route className="h-3 w-3" />
            {stringToSentenceCase(sub_intent)}
          </div>
        ))}

        {tagsToDisplay?.map((tag, index) => (
          <div
            key={`${tag}-${index}`}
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
              <TabsContent value="general" className="pt-1 mt-0 ">
                <BodySmall className="min-h-[2rem]">{generalSummary}</BodySmall>
              </TabsContent>

              {/* Tab content - Transfer summary */}
              {showTransferTab && (
                <TabsContent value="transfer" className="pt-1 mt-0 ">
                  <BodySmall className="min-h-[2rem]">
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
