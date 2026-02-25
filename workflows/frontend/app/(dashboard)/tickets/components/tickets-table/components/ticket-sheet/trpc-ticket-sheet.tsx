'use client';

import { useState, useRef, useEffect } from 'react';
import { format } from 'date-fns';
import {
  Phone,
  Clock,
  ArrowRight,
  Copy,
  Mail,
  MessageSquare,
  User,
  IdCard,
  FileText,
  Tag,
  ChevronRight,
  Target,
  Computer,
  ThumbsUp,
  ThumbsDown,
} from 'lucide-react';
import { Button } from '@/components/ui/button';
import { ScrollArea } from '@/components/ui/scroll-area';
import { Skeleton } from '@/components/ui/skeleton';
import { SheetDescription, SheetHeader, SheetTitle } from '@/components/ui/sheet';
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
import { handleCopyText } from '@/app/utils/userActions/clipboard/copyText';
import { StatusCell } from '@/app/(dashboard)/knowledge/shared/table-cells/status-cell';
import { MessageList } from '@/app/(dashboard)/agents/detail/components/side-windows/voice-chat/components/message-list';
import { EmailMessageList } from '@/components/messages/emailMessages/emailMessages';
import { formatDuration } from '@/app/(dashboard)/utils';
import { useScrollAreaHeight } from './utils';
import { BodySmall, Heading5, Heading6 } from '@/components/typography/brand';
import { WithIcon } from '@/components/typography/brand/Icon';
import { TextContainer } from '@/components/containers/TextContainer';
import { stringToSentenceCase } from '@/lib/strings/stringToSentenceCase';
import { SentimentChip } from '@/components/chips/SentimentChip';
import { ResolutionStatusBadge } from '@/components/chips/ResolutionChip';
import ObjectFormatter from '@/components/configs/objectFormatter';
import { toast } from 'sonner';
import { useAtomValue } from 'jotai';
import { activeOrgTokenAtom } from '@/jotai/auth';
import { TicketMedium, TicketStatus } from '@/app/(dashboard)/tickets/types';
import useIsUserInGiga from '@/hooks/auth/useIsGigaEmployee';
import DeleteButton from '../delete-button';
import { useTickets, useTrpcTicketSheet } from '@/app/(dashboard)/tickets/page.state';
import { deleteDocument } from '@/app/(dashboard)/mobile_numbers/actions';
import { formatPhoneNumber } from '@/lib/formatters/formatPhoneNumber';
import { useCustomFieldFeedback } from './hooks';
import {
  MEDIUM_LABELS,
  CHANNEL_LABELS,
  STATUS_LABELS,
  SENTIMENT_LABELS,
  HALLUCINATION_SEVERITY_LABELS,
  HALLUCINATION_TYPE_LABELS,
  ENVIRONMENT_LABELS,
  Environment,
  mapMessagesToOpenAI,
  msToSeconds,
  toSessionAnalysisForBadge,
  resolveCustomFields,
} from './trpc-types';
import type { TicketAnalysis, ResolvedCustomField } from './trpc-types';

// ── Props ──

interface TrpcTicketSheetProps {
  conversationId: string;
  onClose: () => void;
}

// ── Component ──

export const TrpcTicketSheet = ({ conversationId, onClose }: TrpcTicketSheetProps) => {
  const [isSummaryExpanded, setIsSummaryExpanded] = useState(false);
  const [activeTab, setActiveTab] = useState('transcript');
  const [underlineStyle, setUnderlineStyle] = useState({ left: 0, width: 0 });
  const contentRef = useRef<HTMLDivElement>(null);
  const tabsHeaderRef = useRef<HTMLDivElement>(null);
  const containerRef = useRef<HTMLDivElement>(null);

  const accessToken = useAtomValue(activeOrgTokenAtom);
  const isInGiga = useIsUserInGiga();
  const { refetch } = useTickets();

  const { ticket, isLoading, isError } = useTrpcTicketSheet(conversationId);

  const {
    feedbackSubmitting,
    existingFeedback,
    handleThumbsUp,
    handleThumbsDown,
    feedbackDialogOpen,
    setFeedbackDialogOpen,
    feedbackReason,
    setFeedbackReason,
    selectedCustomField,
    onDialogSubmit,
    cancelFeedbackDialog,
  } = useCustomFieldFeedback({
    conversationId: ticket?.conversation_id,
    medium: ticket?.medium,
    accessToken,
  });

  const scrollAreaHeight = useScrollAreaHeight({
    contentRef,
    tabsHeaderRef,
    containerRef,
    isExpanded: true,
    isSummaryExpanded,
  });

  useEffect(() => {
    scrollAreaHeight.recalculate();
  }, [ticket]);

  // Update underline position when active tab changes
  useEffect(() => {
    if (!tabsHeaderRef.current) return;
    const activeButton = tabsHeaderRef.current.querySelector(`[data-state="active"]`);
    if (activeButton) {
      const rect = activeButton.getBoundingClientRect();
      const listRect = tabsHeaderRef.current.getBoundingClientRect();
      setUnderlineStyle({
        left: rect.left - listRect.left + tabsHeaderRef.current.scrollLeft,
        width: rect.width,
      });
    }
  }, [activeTab, ticket]);

  const handleDeleteDocument = async () => {
    if (accessToken == null || ticket == null) return;
    const success = await deleteDocument(
      accessToken,
      ticket.conversation_id,
      MEDIUM_LABELS[ticket.medium] ?? 'unknown',
    );
    if (success) {
      toast.success('Document deleted successfully');
      const url = new URL(window.location.href);
      url.searchParams.delete('call_id');
      url.searchParams.delete('conversation_id');
      window.history.replaceState({}, '', url.toString());
      refetch();
      onClose();
    } else {
      toast.error('Failed to delete document');
    }
  };

  // ── Loading / error state ──

  if (isError) {
    return (
      <div className="flex flex-col items-center justify-center h-full gap-2 text-secondary">
        <BodySmall>Failed to load ticket</BodySmall>
      </div>
    );
  }

  if (isLoading || ticket == null) {
    return (
      <div className="flex flex-col h-full border-t pt-0 px-4">
        <div className="flex flex-col gap-4 pt-4">
          {[...Array(6)].map((_, i) => (
            <div key={i} className={`flex gap-3 ${i % 2 === 0 ? '' : 'flex-row-reverse'}`}>
              <Skeleton className="w-8 h-8 rounded-full shrink-0" />
              <div
                className={`flex flex-col gap-2 ${i % 2 === 0 ? 'items-start' : 'items-end'} flex-1`}
              >
                <Skeleton className="h-3 w-16" />
                <Skeleton className={`h-16 ${i % 2 === 0 ? 'w-3/4' : 'w-2/3'} rounded-lg`} />
              </div>
            </div>
          ))}
        </div>
      </div>
    );
  }

  // ── Derived values ──

  const analysis = ticket.analysis;
  const sentiment = analysis != null ? SENTIMENT_LABELS[analysis.sentiment] : undefined;
  const durationSeconds = msToSeconds(ticket.call_duration_ms);
  const mediumLabel = MEDIUM_LABELS[ticket.medium] ?? 'unknown';
  const channelLabel = CHANNEL_LABELS[ticket.channel] ?? 'unknown';
  const statusLabel = STATUS_LABELS[ticket.status] ?? 'unknown';
  const mediumEnum = mediumLabel as TicketMedium;

  const customFields = resolveCustomFields(ticket.custom_fields);
  const messages = mapMessagesToOpenAI(ticket.messages);
  const firstNonToolMessage = messages.find((m) => m.role !== 'tool');
  const variableStoreData = firstNonToolMessage?.variable_store ?? {};

  const hasDetails = !!(
    analysis?.disposition_reason ||
    ticket.ticket_type ||
    (analysis?.tags && analysis.tags.length > 0) ||
    analysis?.resolution_status != null ||
    Object.keys(variableStoreData).length > 0 ||
    analysis?.intent ||
    (ticket.environment != null && ticket.environment !== Environment.Production) ||
    customFields.length > 0 ||
    (isInGiga && analysis?.resolution_reasoning && analysis.resolution_reasoning.length > 0)
  );

  const hasHallucinations = !!(
    analysis?.hallucination_severity != null &&
    analysis?.hallucination_result &&
    (isInGiga || HALLUCINATION_SEVERITY_LABELS[analysis.hallucination_severity] === 'High')
  );

  // ── Title + icon by medium ──

  const mediumConfigs = {
    voice: {
      title: (channelLabel === 'phone' ? 'Voice' : 'Web') + ' call details',
      icon: <Phone />,
    },
    chat: { title: 'Chat details', icon: <MessageSquare /> },
    email: { title: 'Email details', icon: <Mail /> },
  };
  const mediumConfig =
    mediumConfigs[mediumLabel as keyof typeof mediumConfigs] ?? mediumConfigs.chat;

  return (
    <>
      <div className="flex flex-col h-full border-t pt-0" ref={containerRef}>
        <div className="px-4 flex flex-col h-full">
          <div ref={contentRef}>
            <div>
              <SheetHeader>
                <SheetTitle className="sr-only">{mediumConfig.title}</SheetTitle>
                <SheetDescription className="sr-only">
                  View details for this ticket including transcript and session analysis.
                </SheetDescription>
                <TextContainer variant="heading-5" justify="between" direction="row">
                  <Heading5>
                    <WithIcon icon={mediumConfig.icon} iconSize="md">
                      {mediumConfig.title}
                    </WithIcon>
                  </Heading5>
                  <TooltipProvider>
                    <div className="flex items-center">
                      {sentiment && (
                        <div className="px-0">
                          <SentimentChip
                            sentiment={sentiment}
                            reasoning={analysis?.sentiment_reasoning}
                          />
                        </div>
                      )}
                      {statusLabel && <StatusCell status={statusLabel as TicketStatus} />}
                      {isInGiga && <DeleteButton onDelete={handleDeleteDocument} />}
                    </div>
                  </TooltipProvider>
                </TextContainer>
              </SheetHeader>
            </div>

            <TextContainer variant="body-sm">
              {/* Agent name and version */}
              <BodySmall>
                <WithIcon icon={<User />}>
                  {`${ticket.agent_name || 'Ticket agent'}${
                    ticket.agent_version && Number(ticket.agent_version) > 0
                      ? ' v' + ticket.agent_version
                      : ' - Draft'
                  }`}
                </WithIcon>
              </BodySmall>

              {/* Agent ID + Ticket ID */}
              <BodySmall>
                <WithIcon icon={<IdCard />}>
                  <span>
                    Agent: (
                    <span className="text-secondary">
                      {ticket.agent_id
                        ? ticket.agent_id.length > 10
                          ? `${ticket.agent_id.slice(0, 10)}...`
                          : ticket.agent_id
                        : 'unknown'}
                    </span>
                    )
                  </span>
                  {ticket.agent_id && (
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

                <WithIcon icon={<FileText />} className="ml-4">
                  <span>
                    Ticket ID: (
                    <span className="text-secondary">{ticket.conversation_id.slice(0, 10)}...</span>
                    )
                  </span>
                  <Button
                    variant="ghost"
                    size="icon"
                    onClick={() => handleCopyText(ticket.conversation_id, 'Ticket ID')}
                    className="h-4 w-4 hover:bg-hover"
                  >
                    <Copy className="h-4 w-4" />
                  </Button>
                </WithIcon>
              </BodySmall>

              {/* Voice: phone numbers */}
              {mediumLabel === 'voice' && ticket.from_number && (
                <BodySmall>
                  <WithIcon icon={channelLabel === 'phone' ? <Phone /> : <Computer />}>
                    <span className="font-medium">{formatPhoneNumber(ticket.from_number)}</span>
                    <ArrowRight className="h-3 w-3 text-muted-foreground" />
                    <span className="font-medium">{formatPhoneNumber(ticket.to_number ?? '')}</span>
                    {ticket.transfer_to && (
                      <>
                        <ArrowRight className="h-3 w-3 text-muted-foreground" />
                        <span className="font-medium">{formatPhoneNumber(ticket.transfer_to)}</span>
                      </>
                    )}
                  </WithIcon>
                </BodySmall>
              )}

              {/* Email: from → to */}
              {mediumLabel === 'email' && ticket.email_from && (
                <BodySmall>
                  <WithIcon icon={<Mail />}>
                    <span className="font-medium">{ticket.email_from}</span>
                    {ticket.email_to?.[0] && (
                      <>
                        <ArrowRight className="h-3 w-3 text-muted-foreground" />
                        <span className="font-medium">{ticket.email_to[0]}</span>
                      </>
                    )}
                  </WithIcon>
                </BodySmall>
              )}

              {/* Timestamps */}
              <BodySmall>
                <WithIcon icon={<Clock />}>
                  {format(new Date(ticket.created_at), 'MMM dd, yyyy HH:mm')}
                  {ticket.finished_at &&
                    ` - ${format(new Date(ticket.finished_at), 'MMM dd, yyyy HH:mm')}`}
                  {durationSeconds != null && ` (${formatDuration(durationSeconds)})`}
                </WithIcon>
              </BodySmall>

              {/* Email: subject */}
              {mediumLabel === 'email' && ticket.email_subject && (
                <TextContainer variant="heading-6" isBorder={true}>
                  <Heading6>Subject</Heading6>
                  <BodySmall>{stringToSentenceCase(ticket.email_subject)}</BodySmall>
                </TextContainer>
              )}

              {/* Session Analysis Summary */}
              {analysis?.summary && (
                <div className="flex flex-col gap-2">
                  <TextContainer variant="heading-6" isBorder={true}>
                    <SummarySection
                      generalSummary={analysis.summary}
                      transferSummary={analysis.transfer_summary}
                      isInGiga={isInGiga}
                      isSummaryExpanded={isSummaryExpanded}
                      setIsSummaryExpanded={setIsSummaryExpanded}
                    />
                  </TextContainer>

                  {/* Tags row */}
                  <TagsRow
                    analysis={analysis}
                    mediumEnum={mediumEnum}
                    environment={ticket.environment}
                  />
                </div>
              )}
            </TextContainer>
          </div>

          {/* ── Tabs ── */}
          <Tabs
            value={activeTab}
            onValueChange={setActiveTab}
            className="w-full relative mt-4 flex flex-col flex-1"
          >
            <div className="relative border-b border-border">
              <TabsList
                className="flex w-full overflow-x-auto overflow-y-hidden whitespace-nowrap bg-transparent relative justify-start rounded-none [&::-webkit-scrollbar]:hidden [-ms-overflow-style:none] [scrollbar-width:none]"
                ref={tabsHeaderRef}
              >
                <TabsTrigger
                  value="transcript"
                  className="relative data-[state=active]:text-primary data-[state=active]:shadow-none data-[state=active]:bg-transparent rounded-none transition-colors w-max mr-6"
                >
                  Transcript
                </TabsTrigger>

                {hasDetails && (
                  <TabsTrigger
                    value="details"
                    className="relative data-[state=active]:text-primary data-[state=active]:shadow-none data-[state=active]:bg-transparent rounded-none transition-colors w-max mr-6"
                  >
                    Details
                  </TabsTrigger>
                )}

                {hasHallucinations && (
                  <TabsTrigger
                    value="hallucinations"
                    className="relative data-[state=active]:text-primary data-[state=active]:shadow-none data-[state=active]:bg-transparent rounded-none transition-colors w-max mr-6"
                  >
                    Hallucinations
                  </TabsTrigger>
                )}

                {/* Sliding underline */}
                <div
                  className="absolute bottom-0 h-[3px] bg-primary transition-all duration-300 ease-out pointer-events-none"
                  style={{
                    left: `${underlineStyle.left}px`,
                    width: `${underlineStyle.width}px`,
                  }}
                />
              </TabsList>
            </div>

            {/* ── Transcript tab ── */}
            <TabsContent value="transcript" className="mt-4 flex-1">
              <ScrollArea className="pr-4" style={{ height: scrollAreaHeight.value }}>
                <div>
                  {messages.length > 0 ? (
                    mediumLabel === 'email' ? (
                      <EmailMessageList messages={messages} />
                    ) : (
                      <MessageList
                        key={ticket.conversation_id}
                        messages={messages}
                        isShowTimestamp={mediumLabel === 'voice'}
                        isEnableTranslations={true}
                        ticketId={ticket.conversation_id}
                        ticketMedium={mediumLabel}
                      />
                    )
                  ) : (
                    <p className="text-sm text-muted-foreground">
                      No conversation history available.
                    </p>
                  )}
                  <div className="h-8" />
                </div>
              </ScrollArea>
            </TabsContent>

            {/* ── Details tab ── */}
            <TabsContent value="details" className="mt-4 flex-1">
              <ScrollArea className="pr-4" style={{ height: scrollAreaHeight.value }}>
                <div className="flex flex-col gap-4 pb-16">
                  {/* Resolution Reasoning */}
                  {isInGiga &&
                    analysis?.resolution_reasoning &&
                    analysis.resolution_reasoning.length > 0 && (
                      <TextContainer variant="heading-6">
                        <Heading6>Resolution Reasoning</Heading6>
                        <BodySmall>
                          <ul className="list-disc pl-4 text-xs space-y-1">
                            {analysis.resolution_reasoning.map((reason, index) => (
                              <li key={index}>{reason}</li>
                            ))}
                          </ul>
                        </BodySmall>
                      </TextContainer>
                    )}

                  {/* Ticket Type */}
                  {ticket.ticket_type && (
                    <TextContainer variant="heading-6">
                      <Heading6>Ticket Type</Heading6>
                      <BodySmall>{stringToSentenceCase(ticket.ticket_type)}</BodySmall>
                    </TextContainer>
                  )}

                  {/* Reason */}
                  {analysis?.disposition_reason && (
                    <TextContainer variant="heading-6">
                      <Heading6>Reason</Heading6>
                      <BodySmall>{stringToSentenceCase(analysis.disposition_reason)}</BodySmall>
                    </TextContainer>
                  )}

                  {/* Intent */}
                  {analysis?.intent && (
                    <TextContainer variant="heading-6">
                      <Heading6>Intent</Heading6>
                      <BodySmall>{stringToSentenceCase(analysis.intent)}</BodySmall>
                    </TextContainer>
                  )}

                  {/* Environment */}
                  {ticket.environment != null && ticket.environment !== Environment.Production && (
                    <TextContainer variant="heading-6">
                      <Heading6>Environment</Heading6>
                      <BodySmall>
                        {stringToSentenceCase(ENVIRONMENT_LABELS[ticket.environment] ?? 'unknown')}
                      </BodySmall>
                    </TextContainer>
                  )}

                  {/* Tags */}
                  {analysis?.tags && analysis.tags.length > 0 && (
                    <TextContainer variant="heading-6">
                      <Heading6>Tags</Heading6>
                      <BodySmall>
                        {analysis.tags.map((tag) => stringToSentenceCase(tag)).join(', ')}
                      </BodySmall>
                    </TextContainer>
                  )}

                  {/* Voice: error details */}
                  {mediumLabel === 'voice' &&
                    ticket.error_details &&
                    ticket.error_details !== '' && (
                      <TextContainer variant="heading-6">
                        <Heading6>Error Details</Heading6>
                        <BodySmall>{stringToSentenceCase(ticket.error_details)}</BodySmall>
                      </TextContainer>
                    )}

                  {/* Initialization Values / Variable Store */}
                  {(ticket.initialization_values != null ||
                    Object.keys(variableStoreData).length > 0) && (
                    <TextContainer variant="heading-6">
                      <Heading6>Initialization Values</Heading6>
                      <div>
                        <ObjectFormatter
                          config={{
                            ...(ticket.initialization_values ?? {}),
                            ...variableStoreData,
                          }}
                          keysToDisplay={[]}
                        />
                      </div>
                    </TextContainer>
                  )}

                  {/* Custom Fields */}
                  {customFields.length > 0 && (
                    <CustomFieldsSection
                      customFields={customFields}
                      feedbackSubmitting={feedbackSubmitting}
                      existingFeedback={existingFeedback}
                      onThumbsUp={handleThumbsUp}
                      onThumbsDown={handleThumbsDown}
                    />
                  )}
                </div>
              </ScrollArea>
            </TabsContent>

            {/* ── Hallucinations tab ── */}
            {hasHallucinations && analysis != null && (
              <TabsContent value="hallucinations" className="mt-4 flex-1">
                <ScrollArea className="pr-4" style={{ height: scrollAreaHeight.value }}>
                  <div className="flex flex-col gap-4">
                    <HallucinationSection analysis={analysis} />
                  </div>
                </ScrollArea>
              </TabsContent>
            )}
          </Tabs>
        </div>
      </div>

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
            <Button variant="outline" onClick={cancelFeedbackDialog}>
              Cancel
            </Button>
            <Button
              onClick={onDialogSubmit}
              disabled={!feedbackReason.trim() || selectedCustomField == null}
            >
              Submit
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </>
  );
};

// ── Sub-components ──

const HallucinationSection = ({ analysis }: { analysis: TicketAnalysis }) => {
  const severityLabel =
    analysis.hallucination_severity != null
      ? HALLUCINATION_SEVERITY_LABELS[analysis.hallucination_severity]
      : null;
  const typeLabel =
    analysis.hallucination_type != null
      ? HALLUCINATION_TYPE_LABELS[analysis.hallucination_type]
      : null;

  return (
    <TextContainer variant="heading-6">
      <Heading6>Hallucination Detection</Heading6>
      <div
        className={`mt-2 p-3 rounded-md ${
          severityLabel === 'High'
            ? 'bg-destructive/10 border border-destructive/20'
            : 'bg-amber-500/10 border border-amber-500/20'
        }`}
      >
        {severityLabel === 'High' && typeLabel != null && (
          <div className="mb-2">
            <span className="font-semibold">Type: </span>
            <span className="text-destructive">
              {typeLabel.replaceAll('_', ' ').replace(/\b\w/g, (c) => c.toUpperCase())}
            </span>
          </div>
        )}
        {(severityLabel === 'Low' || severityLabel === 'None') && (
          <div className="mb-2">
            <span className="font-semibold">Severity: </span>
            <span className="text-amber-500">{severityLabel}</span>
          </div>
        )}
        {analysis.hallucination_reasoning && (
          <div>
            <span className="font-semibold">Reasoning:</span>
            <p className="mt-1 text-sm">{analysis.hallucination_reasoning}</p>
          </div>
        )}
      </div>
    </TextContainer>
  );
};

const TagsRow = ({
  analysis,
  mediumEnum,
  environment,
}: {
  analysis: TicketAnalysis;
  mediumEnum: TicketMedium;
  environment: Environment;
}) => {
  const tagsToDisplay: string[] = analysis.tags ?? [];

  return (
    <span className="w-[550px] overflow-x-auto [&::-webkit-scrollbar]:hidden [-ms-overflow-style:none] [scrollbar-width:none]">
      <div className="flex gap-3 flex-nowrap min-w-max">
        {analysis.resolution_status != null && (
          <ResolutionStatusBadge
            session_analysis={toSessionAnalysisForBadge(analysis)}
            ticketMedium={mediumEnum}
            transferReason={analysis.disposition_reason}
          />
        )}

        {environment != null && environment !== Environment.Production && (
          <div
            className={`items-center rounded-full pl-2 pr-3 py-1 text-xs flex gap-1.5 font-medium shadow-sm border border-border/50 ${
              environment === Environment.Development
                ? 'bg-yellow-500/30'
                : 'bg-background-secondary/60'
            }`}
          >
            {stringToSentenceCase(ENVIRONMENT_LABELS[environment] ?? 'unknown')}
          </div>
        )}

        {analysis.intent?.trim() && (
          <div className="items-center rounded-full px-3 py-1 text-xs bg-background-secondary/60 flex gap-1.5 font-medium shadow-sm border border-border/50">
            <Target className="h-3 w-3" />
            {stringToSentenceCase(analysis.intent)}
          </div>
        )}

        {tagsToDisplay.map((tag, index) => (
          <div
            key={`tag-${tag}-${index}`}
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

interface SummarySectionProps {
  generalSummary: string;
  transferSummary: string | null;
  isInGiga: boolean;
  isSummaryExpanded: boolean;
  setIsSummaryExpanded: (expanded: boolean) => void;
}

const SummarySection = ({
  generalSummary,
  transferSummary,
  isInGiga,
  isSummaryExpanded,
  setIsSummaryExpanded,
}: SummarySectionProps) => {
  const showTransferTab = isInGiga && transferSummary && transferSummary.trim().length > 0;
  const [summaryTab, setSummaryTab] = useState('general');

  return (
    <div>
      <div className="flex items-center justify-between w-full">
        <Tabs value={summaryTab} onValueChange={setSummaryTab} className="w-full">
          <div className="flex items-center justify-between">
            <TabsList className="flex justify-start bg-transparent p-0 rounded-none border-none">
              <TabsTrigger
                value="general"
                className="mr-5 text-primary transition-colors data-[state=active]:text-primary data-[state=active]:font-normal data-[state=active]:cursor-default data-[state=inactive]:text-secondary data-[state=inactive]:cursor-pointer bg-transparent p-0 shadow-none data-[state=active]:shadow-none rounded-none border-none"
              >
                <Heading6 className="hover:text-primary">General summary</Heading6>
              </TabsTrigger>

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
              <TabsContent value="general" className="pt-1 mt-0">
                <BodySmall className="min-h-[2rem] transition-opacity duration-200">
                  {generalSummary}
                </BodySmall>
              </TabsContent>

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

const CustomFieldsSection = ({
  customFields,
  feedbackSubmitting,
  existingFeedback,
  onThumbsUp,
  onThumbsDown,
}: {
  customFields: ResolvedCustomField[];
  feedbackSubmitting: Record<string, boolean>;
  existingFeedback: Record<string, { is_correct: boolean; reason: string }>;
  onThumbsUp: (cf: ResolvedCustomField) => void;
  onThumbsDown: (cf: ResolvedCustomField) => void;
}) => {
  return (
    <TextContainer variant="heading-6">
      <Heading6>Custom Fields</Heading6>
      <div className="mt-2 space-y-2">
        {customFields.map((cf, idx) => {
          const name = cf.field_name || `Field ${idx + 1}`;
          const value = cf.value;

          if (
            value == null ||
            (cf.field_type === 'string' && (value as string).trim() === '') ||
            (cf.field_type === 'object' &&
              Object.keys(value as Record<string, unknown>).length === 0)
          ) {
            return null;
          }

          const isSubmitting = feedbackSubmitting[name];
          const existingFb = existingFeedback[name];
          const hasExistingFeedback = !!existingFb;

          return (
            <div
              key={`${name}-${idx}`}
              className="flex items-start justify-between rounded-md bg-background-secondary/60 px-3 py-2 border border-border/30"
            >
              <div className="min-w-[180px] pr-3">
                <BodySmall>
                  <span className="font-medium">{stringToSentenceCase(name)}</span>
                </BodySmall>
                <BodySmall className="text-muted-foreground text-[11px] mt-0.5">
                  {cf.field_type}
                </BodySmall>
              </div>
              <div className="flex-1 flex items-start gap-2">
                <div className="flex-1">
                  {cf.field_type === 'object' ? (
                    <ObjectFormatter config={value as Record<string, unknown>} keysToDisplay={[]} />
                  ) : (
                    <BodySmall className="break-words">
                      {cf.field_type === 'boolean' ? (value ? 'true' : 'false') : String(value)}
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
                            onClick={() => onThumbsUp(cf)}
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
                        {hasExistingFeedback && existingFb.is_correct ? 'Correct' : 'Correct value'}
                      </TooltipContent>
                    </Tooltip>
                    <Tooltip>
                      <TooltipTrigger asChild>
                        <span className="inline-block">
                          <Button
                            variant="ghost"
                            size="icon"
                            onClick={() => onThumbsDown(cf)}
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
  );
};
