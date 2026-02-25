import { Agent, AgentApprovalStatus, AgentType, Channel, SystemPromptStatus } from '../../../types';
import { SaveButton } from './save-button';
import { Body, BodyLarge, BodySmall } from '@/components/typography/brand';
import { Badge } from '@/components/ui/badge';
import { cn } from '@/lib/utils';
import {
  AlertCircle,
  Brain,
  CheckCircle,
  CircleDot,
  Copy,
  HammerIcon,
  History,
  Link,
  Loader2,
  Lock,
  MessageSquare,
  Mic,
  PencilLine,
  Split,
} from 'lucide-react';
import { toast } from 'sonner';
import { EditButton } from './edit-button';
import { HistoryButton } from './history-button';
import {
  activeFileAtom,
  agentStateTransitionMessageAtom,
  isDevModeAtom,
  selectedAgentAtom,
  isChannelSwitchingAtom,
} from '@/jotai/agents';
import { DEMO_WEBSITE_INDIVIDUAL_AGENT_BASE_URL } from '../../../constants';
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuTrigger,
} from '@/components/ui/dropdown-menu';
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from '@/components/ui/dialog';
import { useEffect, useState } from 'react';
import { useAtom, useAtomValue, useSetAtom } from 'jotai';
import { selectedChannelAtom } from '@/jotai/agents';
import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import { Label } from '@/components/ui/label';
import useIsMemberRole from '@/hooks/auth/useIsMemberRole';
import { isAgentEditingLocked } from '../../../utils/isAgentEditingLocked';
import { useAuthInfo } from '@propelauth/react';
import { GenerateTestCasesButton } from './generate-test-cases-button';
import { GeneratedTestCasesDialog } from './generated-test-cases-dialog';
import { TestCase } from '../../../types';
import useIsUserInGiga from '@/hooks/auth/useIsGigaEmployee';
import { activeOrgTokenAtom } from '@/jotai/auth';
import useGetFullName from '@/hooks/auth/useGetFullName';
import { useRouter } from 'next/navigation';
import { APP_ROUTES } from '@/app/routes';
import { TEST_CASES_GENERATED_FROM_SELECTION_EVENT } from '@/components/Markdown/components/SelectionTestCaseButton';
import { pluralize } from '../../../utils';
import { deriveFetchChannel } from '@/app/(dashboard)/agents/utils/deriveChannel';
import { SidebarContentMode } from '@/jotai/dashboard';
import { Tooltip, TooltipContent, TooltipTrigger, TooltipProvider } from '@/components/ui/tooltip';
import { useTesterSidebar } from '@/app/(dashboard)/agents/hooks/useTesterSidebar';

interface AgentHeaderProps {
  selected_agent: Agent;
  isStaging: boolean;
  isAutoSaving: boolean;
  isAwaitingSave: boolean;
  isDemoVisible: boolean;
  isDuplicating: boolean;
  hasSaveError: boolean;
  onDuplicate: (agentId: string, agentType: AgentType, name: string) => void;
  onStage: () => void;
  onEdit: () => void;
  onSaveBeforeEdit: () => void;
  onHistory: () => void;
  setInitialAgentState: (agent: Agent | null | ((prev: Agent | null) => Agent | null)) => void;
}

export const AgentHeader = ({
  selected_agent,
  isStaging,
  isAutoSaving,
  isAwaitingSave,
  isDemoVisible,
  hasSaveError,
  onDuplicate,
  onStage,
  onEdit,
  onSaveBeforeEdit,
  onHistory,
  setInitialAgentState,
}: AgentHeaderProps) => {
  const isMember = useIsMemberRole();
  const isDevMode = useAtomValue(isDevModeAtom);
  const isInGiga = useIsUserInGiga();
  const templateType = selected_agent.agent_template?.agent_type || selected_agent.agent_type;
  const [channel, setChannel] = useAtom(selectedChannelAtom);
  const [, setIsChannelSwitching] = useAtom(isChannelSwitchingAtom);

  // Initialize/fix channel based on template agent_type; do not override valid user choice
  useEffect(() => {
    if (!selected_agent) return;
    if (templateType === AgentType.MULTI_MODAL) {
      if (channel !== Channel.VOICE && channel !== Channel.CHAT) {
        setChannel(Channel.VOICE);
      }
      return;
    }
    // For single-channel types, force the channel from agent_type
    if (templateType === AgentType.VOICE && channel !== Channel.VOICE) {
      setChannel(Channel.VOICE);
      return;
    }
    if (templateType === AgentType.CHAT && channel !== Channel.CHAT) {
      setChannel(Channel.CHAT);
      return;
    }
  }, [selected_agent?.id, channel, templateType]);

  // Listen for test cases generated from text selection
  useEffect(() => {
    if (!isInGiga) return;

    const handleTestCasesFromSelection = (event: CustomEvent) => {
      const { testCases } = event.detail;
      setGeneratedCases(testCases);
      setShowGeneratedDialog(true);
      toast.success(
        `Generated ${testCases.length} ${pluralize(testCases.length, 'test case')} from selection.`,
      );
    };

    window.addEventListener(
      TEST_CASES_GENERATED_FROM_SELECTION_EVENT,
      handleTestCasesFromSelection as EventListener,
    );

    return () => {
      window.removeEventListener(
        TEST_CASES_GENERATED_FROM_SELECTION_EVENT,
        handleTestCasesFromSelection as EventListener,
      );
    };
  }, [isInGiga]);

  const [isDiplayDuplicateDialog, setIsDiplayDuplicateDialog] = useState<boolean>(false);
  const [duplicateName, setDuplicateName] = useState<string>(`${selected_agent.name} (Copy)`);
  const router = useRouter();
  const selectedAgent = useAtomValue(selectedAgentAtom);
  const setSelectedAgent = useSetAtom(selectedAgentAtom);
  const activeFile = useAtomValue(activeFileAtom);
  const setAgentStateTransitionMessage = useSetAtom(agentStateTransitionMessageAtom);
  const { userClass } = useAuthInfo();
  const accessToken = useAtomValue(activeOrgTokenAtom);
  const fullName = useGetFullName();

  // State for generated test-cases preview
  const [generatedCases, setGeneratedCases] = useState<TestCase[]>([]);
  const [showGeneratedDialog, setShowGeneratedDialog] = useState(false);

  const isAgentLocked =
    selectedAgent && userClass ? isAgentEditingLocked(selectedAgent, userClass) : false;
  const isDraft = selected_agent.is_draft || selected_agent.version == null;
  const autoSaveLabel = 'Saving...';
  const savedLabel = 'Draft saved';

  // Function to truncate agent ID
  const agentTemplateId = selected_agent.agent_template.id;
  const truncatedAgentTemplateId =
    agentTemplateId && agentTemplateId.length > 10
      ? `${agentTemplateId.substring(0, 10)}...`
      : agentTemplateId;

  const handleDuplicate = (agentType: AgentType) => {
    if (!duplicateName.trim()) {
      toast.error('Please enter a name for the duplicated agent');
      return;
    }
    onDuplicate(selected_agent.id, agentType, duplicateName.trim());
    setIsDiplayDuplicateDialog(false);
  };

  return (
    <div className="sticky top-0 z-50">
      <div
        className={cn(
          'flex flex-col gap-4 py-1 border-b',
          'bg-background/95 backdrop-blur supports-[backdrop-filter]:bg-background/60',
        )}
      >
        {/* Top row: Main info */}
        <div className="flex items-center justify-between w-full">
          <div className="flex items-center flex-1 overflow-hidden">
            {/* Agent name, type, version and ID - all on one line */}
            <div className="flex flex-col gap-1 pl-4 w-full overflow-hidden">
              {selected_agent?.name && (
                <div className="flex items-center gap-2 min-w-0 whitespace-nowrap overflow-x-auto hide-scrollbar [&::-webkit-scrollbar]:hidden [-ms-overflow-style:none] [scrollbar-width:none]">
                  <BodyLarge>{selected_agent.name}</BodyLarge>

                  <Badge
                    variant="secondary"
                    className={cn(
                      'text-xs font-medium flex items-center gap-1.5 px-2.5 py-1 rounded-full transition-colors',
                      (selected_agent.is_live && !selected_agent?.experiment?.is_in_experiment) ||
                        selected_agent?.experiment?.traffic_percentage > 0
                        ? 'bg-green-500/20 text-green-600 dark:text-green-400'
                        : isDraft
                          ? 'bg-yellow-500/20 text-yellow-600 dark:text-yellow-400'
                          : 'bg-background-secondary/20 text-secondary',
                    )}
                  >
                    {(selected_agent.is_live && !selected_agent?.experiment?.is_in_experiment) ||
                    selected_agent?.experiment?.traffic_percentage > 0 ? (
                      <CircleDot className="h-3 w-3" />
                    ) : isDraft ? (
                      <PencilLine className="h-3 w-3" />
                    ) : (
                      <Lock className="h-3 w-3" />
                    )}
                    {(selected_agent.is_live && !selected_agent?.experiment?.is_in_experiment) ||
                    selected_agent?.experiment?.traffic_percentage > 0
                      ? 'Live'
                      : isDraft
                        ? isAgentLocked
                          ? 'Draft (read-only)'
                          : `Draft${selectedAgent?.approval_info?.status === AgentApprovalStatus.PENDING ? ' (In review)' : ''}`
                        : 'Read only'}
                  </Badge>
                  {!isDraft &&
                    (selected_agent?.experiment?.traffic_percentage > 0 ||
                      (selected_agent?.experiment?.traffic_percentage !== 0 &&
                        selected_agent.is_live)) && (
                      <Badge
                        variant="secondary"
                        className="text-xs font-medium flex items-center gap-1.5 px-2.5 py-1 rounded-full transition-colors bg-purple-500/20 text-purple-600 dark:text-purple-400"
                      >
                        <Split className="h-3 w-3" />
                        Traffic
                        {`: ${selected_agent?.experiment?.traffic_percentage || 100}%`}
                      </Badge>
                    )}
                  {templateType !== AgentType.MULTI_MODAL && (
                    <Badge
                      variant="secondary"
                      className={cn(
                        'text-xs font-medium flex items-center gap-1.5 px-2.5 py-1 rounded-full transition-colors',
                        templateType === AgentType.VOICE && 'bg-orange-500/20 text-orange-400',
                        selected_agent.agent_type === AgentType.REASONING &&
                          'bg-purple-500/20 text-purple-400',
                        selected_agent.agent_type === AgentType.CHAT &&
                          'bg-blue-500/20 text-blue-400',
                      )}
                    >
                      {selected_agent.agent_type === AgentType.VOICE && <Mic className="h-3 w-3" />}
                      {selected_agent.agent_type === AgentType.REASONING && (
                        <Brain className="h-3 w-3" />
                      )}
                      {selected_agent.agent_type === AgentType.CHAT && (
                        <MessageSquare className="h-3 w-3" />
                      )}
                      {selected_agent.agent_type === AgentType.VOICE
                        ? 'Voice'
                        : selected_agent.agent_type === AgentType.REASONING
                          ? 'Reasoning'
                          : 'Chat'}
                    </Badge>
                  )}
                  {/* Channel toggle only for MULTI_MODAL templates (stable) */}
                  {templateType === AgentType.MULTI_MODAL && (
                    <div
                      className="inline-flex h-[26px] items-center justify-center rounded-full bg-indigo-500/20 p-0.5 text-indigo-400 backdrop-blur-sm"
                      role="group"
                      aria-label="Channel"
                    >
                      <span className="sr-only">Toggle channel</span>
                      <button
                        type="button"
                        className={cn(
                          'inline-flex items-center rounded-full px-3 h-[22px] text-xs font-medium transition-all',
                          channel === Channel.VOICE
                            ? 'bg-background text-indigo-400 shadow-sm border border-border'
                            : 'text-indigo-400',
                        )}
                        onClick={() => {
                          setIsChannelSwitching(true);
                          setChannel(Channel.VOICE);
                        }}
                        aria-pressed={channel === Channel.VOICE}
                        aria-label="Voice"
                      >
                        <Mic className="h-3 w-3 mr-1" /> Voice
                      </button>
                      <button
                        type="button"
                        className={cn(
                          'inline-flex items-center rounded-full px-3 h-[22px] text-xs font-medium transition-all',
                          channel === Channel.CHAT
                            ? 'bg-background text-indigo-400 shadow-sm border border-border'
                            : 'text-indigo-400',
                        )}
                        onClick={() => {
                          setIsChannelSwitching(true);
                          setChannel(Channel.CHAT);
                        }}
                        aria-pressed={channel === Channel.CHAT}
                        aria-label="Chat"
                      >
                        <MessageSquare className="h-3 w-3 mr-1" /> Chat
                      </button>
                    </div>
                  )}

                  {selected_agent?.version != null &&
                    Number(selected_agent?.version) !== 0 &&
                    Number(selected_agent?.version) !== -1 && (
                      <div className="flex gap-2">
                        <button
                          onClick={() => {
                            navigator.clipboard.writeText(`v${selected_agent?.version}`);
                            toast.success('Version number copied to clipboard');
                          }}
                          className="flex items-center gap-1 group hover:text-primary hover:cursor-pointer"
                        >
                          <span className="text-secondary text-xs group-hover:text-primary">
                            {`v${selected_agent?.version}`}
                          </span>
                          <Copy className="h-3 w-3 text-secondary group-hover:text-primary" />
                        </button>

                        <span className="text-muted-foreground/30">•</span>
                      </div>
                    )}
                  <DropdownMenu>
                    <DropdownMenuTrigger asChild>
                      <div className="flex items-center gap-1 group hover:text-primary hover:cursor-pointer">
                        <span className="text-xs text-secondary group-hover:text-primary">
                          {truncatedAgentTemplateId}
                        </span>
                        <Copy className="h-3 w-3 text-secondary group-hover:text-primary" />
                      </div>
                    </DropdownMenuTrigger>
                    <DropdownMenuContent align="end">
                      <DropdownMenuItem
                        onClick={() => {
                          navigator.clipboard.writeText(agentTemplateId || '');
                          toast.success('Agent ID copied to clipboard');
                        }}
                      >
                        Copy agent ID
                      </DropdownMenuItem>
                      <DropdownMenuItem
                        onClick={() => setIsDiplayDuplicateDialog(true)}
                        disabled={(selectedAgent?.policies?.diffs?.length ?? 0) > 0 || isMember}
                      >
                        Duplicate agent
                      </DropdownMenuItem>
                    </DropdownMenuContent>
                  </DropdownMenu>
                  {(templateType === AgentType.VOICE ||
                    (selected_agent.agent_type === AgentType.MULTI_MODAL &&
                      channel === Channel.VOICE)) && (
                    <button
                      onClick={() => {
                        navigator.clipboard.writeText(
                          `${DEMO_WEBSITE_INDIVIDUAL_AGENT_BASE_URL}?agent_template_id=${agentTemplateId}&name=${selected_agent.name}`,
                        );
                        toast.success('Demo URL copied to clipboard');
                      }}
                      className="flex items-center gap-1 hover:text-foreground"
                    >
                      <Link className="h-3 w-3 text-secondary hover:text-primary hover:cursor-pointer" />
                    </button>
                  )}
                  {isDraft && !isAgentLocked && (
                    <>
                      {isAutoSaving ? (
                        <div className="flex items-center gap-1">
                          <span className="text-xs text-secondary">{autoSaveLabel}</span>
                          <Loader2 className="h-3 w-3 text-secondary animate-spin" />
                        </div>
                      ) : hasSaveError ? (
                        <div className="flex items-center gap-1">
                          <span className="text-xs text-red-500">Error saving</span>
                          <AlertCircle className="h-3 w-3 text-red-500" />
                        </div>
                      ) : (
                        <div className="flex items-center gap-1">
                          <span className="text-xs text-secondary">{savedLabel}</span>
                          <CheckCircle className="h-3 w-3 text-secondary" />
                        </div>
                      )}
                    </>
                  )}
                </div>
              )}
            </div>
          </div>

          {/* Action buttons */}
          <div className="flex items-center self-start flex-shrink-0 ml-4">
            <div className="flex items-center gap-2 bg-background-secondary/20 p-1.5 rounded-lg">
              {isDraft ? (
                <SaveButton
                  onStage={onStage}
                  onEdit={onEdit}
                  isStaging={isStaging}
                  isAutoSaving={isAutoSaving}
                  isAwaitingSave={isAwaitingSave}
                  onSaveBeforeEdit={onSaveBeforeEdit}
                  setInitialAgentState={setInitialAgentState}
                />
              ) : (
                <EditButton onEdit={onEdit} onSaveBeforeEdit={onSaveBeforeEdit} />
              )}
              {/* Button to generate litmus test-cases. Visible only on policy docs and for Giga users. */}
              {isInGiga && (
                <GenerateTestCasesButton
                  onGenerated={(cases) => {
                    setGeneratedCases(cases);
                    setShowGeneratedDialog(true);
                    toast.success(
                      `Generated ${cases.length} test case${cases.length === 1 ? '' : 's'}.`,
                    );
                  }}
                  onError={(err) => toast.error(err.message)}
                />
              )}
              {selected_agent?.approval_info &&
                !selected_agent?.approval_info?.departments?.some(
                  (dept: any) => (dept.approval_threshold_count || 0) > 0,
                ) && (
                  <HistoryToggleButton agentId={selected_agent.id} isDemoVisible={isDemoVisible} />
                )}
              <TestToggleButton agentId={selected_agent.id} />
              <div className="h-6 bg-border/50" />
            </div>
          </div>
        </div>

        <Dialog open={isDiplayDuplicateDialog} onOpenChange={setIsDiplayDuplicateDialog}>
          <DialogContent className="sm:max-w-2xl">
            <DialogHeader>
              <DialogTitle>Duplicate agent</DialogTitle>
              <BodySmall isSecondary={true}>
                Duplicating this agent will create an entirely separate and independent copy, with
                no connection to this version.
              </BodySmall>
            </DialogHeader>
            <div className="grid gap-4 py-4">
              <div className="grid gap-2">
                <Label htmlFor="name">New agent name</Label>
                <Input
                  id="name"
                  value={duplicateName}
                  onChange={(e) => setDuplicateName(e.target.value)}
                  placeholder="New your new agent..."
                />
              </div>
            </div>
            <DialogFooter className="mt-4">
              <Button variant="outline" size="sm" onClick={() => setIsDiplayDuplicateDialog(false)}>
                Cancel
              </Button>
              <div className="flex flex-wrap gap-2">
                <Button variant="default" size="sm" onClick={() => handleDuplicate(AgentType.CHAT)}>
                  Create chat agent
                </Button>
                <Button
                  variant="default"
                  size="sm"
                  onClick={() => handleDuplicate(AgentType.VOICE)}
                >
                  Create voice agent
                </Button>
                <Button
                  variant="default"
                  size="sm"
                  onClick={() => handleDuplicate(AgentType.MULTI_MODAL)}
                >
                  Create multimodal agent
                </Button>
              </div>
            </DialogFooter>
          </DialogContent>
        </Dialog>

        {/* Preview dialog for newly generated test cases */}
        <GeneratedTestCasesDialog
          testCases={generatedCases}
          agentTemplateId={selected_agent.agent_template.id}
          isOpen={showGeneratedDialog}
          onClose={() => setShowGeneratedDialog(false)}
          onSaved={() => {
            // Optionally refresh test cases list or trigger state update
            setGeneratedCases([]);
          }}
        />
      </div>
    </div>
  );
};

interface TestToggleButtonProps {
  agentId: string;
}

const TestToggleButton = ({ agentId }: TestToggleButtonProps) => {
  const { mode: sidebarContentMode, open: isTesterSidebarOpen, toggle } = useTesterSidebar();
  const selectedAgent = useAtomValue(selectedAgentAtom);
  const channel = useAtomValue(selectedChannelAtom);

  const isActive = sidebarContentMode === SidebarContentMode.TESTER && isTesterSidebarOpen;

  const handleToggle = () => {
    toggle(SidebarContentMode.TESTER);
  };

  const isSupported =
    selectedAgent?.id === agentId &&
    (selectedAgent?.agent_type === AgentType.CHAT ||
      selectedAgent?.agent_type === AgentType.VOICE ||
      selectedAgent?.agent_type === AgentType.MULTI_MODAL);

  if (!isSupported) return null;

  const isVoice = deriveFetchChannel(selectedAgent, channel) === Channel.VOICE;
  const actionLabel = isActive
    ? `Close test ${isVoice ? 'voice' : 'chat'}`
    : `Test ${isVoice ? 'voice' : 'chat'}`;
  const Icon = isVoice ? Mic : MessageSquare;

  return (
    <TooltipProvider>
      <Tooltip>
        <TooltipTrigger asChild>
          <Button
            variant="ghost"
            size="icon"
            onClick={handleToggle}
            aria-label={actionLabel}
            title={actionLabel}
            className={cn(
              'relative w-8 h-8 transition-all duration-200 hover:bg-hover',
              isActive
                ? 'bg-hover text-primary hover:text-primary/90'
                : 'text-muted-foreground hover:text-foreground',
            )}
          >
            <Icon className="h-4 w-4" />
          </Button>
        </TooltipTrigger>
        <TooltipContent side="bottom" align="end">
          {actionLabel}
        </TooltipContent>
      </Tooltip>
    </TooltipProvider>
  );
};

interface HistoryToggleButtonProps {
  agentId: string;
  isDemoVisible: boolean;
}

const HistoryToggleButton = ({ agentId, isDemoVisible }: HistoryToggleButtonProps) => {
  const { mode: sidebarContentMode, open: isTesterSidebarOpen, toggle } = useTesterSidebar();
  const selectedAgent = useAtomValue(selectedAgentAtom);

  const isActive = sidebarContentMode === SidebarContentMode.HISTORY && isTesterSidebarOpen;

  const handleToggle = () => {
    toggle(SidebarContentMode.HISTORY);
  };

  // Determine icon based on isDemoVisible and agent type
  const getIcon = () => {
    if (isDemoVisible) {
      return History;
    }
    return selectedAgent?.agent_type === AgentType.CHAT ? MessageSquare : Mic;
  };

  const Icon = getIcon();
  const tooltipText = isDemoVisible ? 'View agent history' : 'Demo this agent';

  return (
    <TooltipProvider>
      <Tooltip>
        <TooltipTrigger asChild>
          <Button
            variant="ghost"
            size="icon"
            onClick={handleToggle}
            className={cn(
              'relative w-8 h-8 transition-all duration-200 hover:bg-hover',
              isActive
                ? 'bg-hover text-primary hover:text-primary/90'
                : 'text-muted-foreground hover:text-foreground',
            )}
          >
            <Icon className="h-4 w-4" />
          </Button>
        </TooltipTrigger>
        <TooltipContent side="bottom" align="end">
          {isActive ? 'Close history' : tooltipText}
        </TooltipContent>
      </Tooltip>
    </TooltipProvider>
  );
};
