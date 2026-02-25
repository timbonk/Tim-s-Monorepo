'use client';

import { Button } from '@/components/ui/button';
import { Card } from '@/components/ui/card';
import {
  selectedAgentAtom,
  isDevModeAtom,
  agentStateTransitionMessageAtom,
  activeFileAtom,
  selectedChannelAtom,
} from '@/jotai/agents';
import { cn } from '@/lib/utils';
import { Tooltip, TooltipContent, TooltipProvider, TooltipTrigger } from '@/components/ui/tooltip';
import { useAtom, useAtomValue, useSetAtom } from 'jotai';
import { publishAgent } from '../../../../actions';
import { X, Copy, Code, ChevronDown, History } from 'lucide-react';
import { AgentVersionResponse, AgentVersionUpdatedBy, Channel, AgentType } from '../../../../types';
import { useState, useEffect, useCallback, useMemo, memo } from 'react';
import { activeOrgTokenAtom } from '@/jotai/auth';
import { APP_ROUTES } from '@/app/routes';
import { deriveFetchChannel } from '@/app/(dashboard)/agents/utils/deriveChannel';
import { useRouter } from 'next/navigation';
import { getAgent } from '../../../../actions';
import { useAgentVersions, QUERY_KEYS } from '../../../../page.state';
import { useQueryClient } from '@tanstack/react-query';
import {
  Dialog,
  DialogContent,
  DialogHeader,
  DialogTitle,
  DialogDescription,
  DialogFooter,
} from '@/components/ui/dialog';
import { useToast } from '@/hooks/use-toast';
import { Body, BodySmall } from '@/components/typography/brand';
import { formatDate } from '@/lib/formatters/formatDate';
import useGetFullName from '@/hooks/auth/useGetFullName';
import { DEMO_WEBSITE_INDIVIDUAL_AGENT_BASE_URL } from '../../../../constants';
import { handleCopyText } from '@/app/utils/userActions/clipboard/copyText';
import useIsUserInGiga from '@/hooks/auth/useIsGigaEmployee';
import { truncateString } from '@/lib/strings/truncateString';
import { DifferentEditorWarningDialog } from '../../dialogs/different-editor-warning-dialog';
import { useAuthInfo } from '@propelauth/react';
import { createNewAgentVersionAndMakeLive } from '../../../../actions';
import { PaginationWrapper } from '@/components/ui/pagination';
import useIsMemberRole from '@/hooks/auth/useIsMemberRole';
import { unlockAgent } from '../../../../actions';
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuTrigger,
} from '@/components/ui/dropdown-menu';
import { generateMakeCallCurl } from '@/lib/curl/makeCallCurl';
import { generateInitializeCallCurl } from '@/lib/curl/initializeCallCurl';
import { formatNumber } from '@/app/utils/numbers';

interface HistoryWindowHeaderProps {
  isHistoryVisible: boolean;
  onHistoryToggle: () => void;
}

const HistoryWindowHeader = ({
  isHistoryVisible,
  onHistoryToggle,
}: HistoryWindowHeaderProps): JSX.Element => {
  return (
    <div className="flex flex-shrink-0 border-b border-border/30 w-full px-4 py-2.5 justify-between items-center">
      <div className="flex items-center gap-2 h-8">
        <History className="h-4 w-4 text-primary" />
        <span className="text text-primary">Agent History</span>
      </div>
      <div className="flex items-center h-8">
        <TooltipProvider delayDuration={0}>
          <Tooltip>
            <TooltipTrigger asChild>
              <Button
                variant="ghost"
                size="icon"
                onClick={onHistoryToggle}
                className={cn(
                  'relative w-8 h-8 transition-all duration-200 hover:bg-hover',
                  isHistoryVisible
                    ? 'text-brand hover:text-brand/90'
                    : 'text-muted-foreground hover:text-foreground',
                )}
              >
                <X className="h-4 w-4" />
              </Button>
            </TooltipTrigger>
            <TooltipContent side="left" className="px-3 py-1.5">
              Hide history
            </TooltipContent>
          </Tooltip>
        </TooltipProvider>
      </div>
    </div>
  );
};

const VersionHistory = ({ onCloseHistoryPanel }: { onCloseHistoryPanel: () => void }) => {
  const isMember = useIsMemberRole();
  const selectedAgent = useAtomValue(selectedAgentAtom);
  const setSelectedAgent = useSetAtom(selectedAgentAtom);
  const accessToken = useAtomValue(activeOrgTokenAtom);
  const isDevMode = useAtomValue(isDevModeAtom);
  const { userClass } = useAuthInfo();
  const channel = useAtomValue(selectedChannelAtom);
  const router = useRouter();
  const queryClient = useQueryClient();
  const fullName = useGetFullName();
  const { toast } = useToast();
  const isGigaEmployee = useIsUserInGiga();

  const [currentPage, setCurrentPage] = useState(1);

  // Determine ticket medium based on channel and agent type
  const ticketMedium = useMemo(() => {
    if (!selectedAgent) return undefined;
    const derivedChannel = deriveFetchChannel(selectedAgent, channel);
    return derivedChannel === Channel.VOICE
      ? 'voice'
      : derivedChannel === Channel.CHAT
        ? 'chat'
        : undefined;
  }, [selectedAgent, channel]);

  const { data, isPending: isVersionsPending } = useAgentVersions(
    selectedAgent?.agent_template?.id,
    currentPage,
    ticketMedium,
  );

  const versions = data?.agents || [];
  const pagination = data?.pagination;

  const hasActiveExperiment =
    versions?.some(
      (version) =>
        version.experiment?.traffic_percentage > 0 &&
        version.experiment?.traffic_percentage !== 100,
    ) ?? false;
  const [publishLoading, setPublishLoading] = useState(false);
  const [publishModalOpen, setPublishModalOpen] = useState(false);
  const [viewModalOpen, setViewModalOpen] = useState(false);
  const [viewLoading, setViewLoading] = useState(false);
  const [selectedVersion, setSelectedVersion] = useState<AgentVersionResponse | null>(null);
  const [agentStateTransitionMessage, setAgentStateTransitionMessage] = useAtom(
    agentStateTransitionMessageAtom,
  );
  const activeFile = useAtomValue(activeFileAtom);
  const [lastEditorModalOpen, setLastEditorModalOpen] = useState(false);
  const [selectedVersionForEdit, setSelectedVersionForEdit] = useState<AgentVersionResponse | null>(
    null,
  );

  const handleEditVersion = useCallback((version: AgentVersionResponse) => {
    setSelectedVersion(version);
  }, []);

  const handleCopyAgentId = useCallback((e: React.MouseEvent, agentId: string) => {
    e.stopPropagation();
    handleCopyText(agentId, 'Agent ID');
  }, []);

  const handleCopyDemoUrl = useCallback(
    (e: React.MouseEvent, version: AgentVersionResponse) => {
      e.stopPropagation();
      const url = `${DEMO_WEBSITE_INDIVIDUAL_AGENT_BASE_URL}?agent_id=${version.id}&name=${encodeURIComponent(version.agent_template.name || selectedAgent?.name || '')}`;
      handleCopyText(url, 'Demo URL');
    },
    [selectedAgent?.name],
  );

  const handleCopyMakeCallCurl = useCallback(
    (e: React.MouseEvent, version: AgentVersionResponse) => {
      e.stopPropagation();
      const curlCommand = generateMakeCallCurl(version.id, selectedAgent);
      handleCopyText(curlCommand, 'Make Call cURL');
    },
    [selectedAgent],
  );

  const handleCopyInitializeCallCurl = useCallback(
    (e: React.MouseEvent, version: AgentVersionResponse) => {
      e.stopPropagation();
      const curlCommand = generateInitializeCallCurl(selectedAgent);
      handleCopyText(curlCommand, 'Initialize Call cURL');
    },
    [selectedAgent],
  );

  const handlePublishVersion = useCallback((version: AgentVersionResponse) => {
    setSelectedVersion(version);
    setPublishModalOpen(true);
  }, []);

  // Handler for viewing a specific version
  const handleViewVersion = useCallback(
    async (version: AgentVersionResponse) => {
      if (!accessToken) return;
      // If we're already viewing this exact version (same id), do nothing.
      if (version.id === selectedAgent?.id) return;
      // Members cannot switch into the draft
      if (isMember && (version.version === null || version.version === undefined)) return;

      // Check for different editor when going to draft version
      if (
        (version.version === null || version.version === undefined) &&
        version?.last_locked_by_id &&
        version.last_locked_by_id !== userClass?.userId
      ) {
        setSelectedVersionForEdit(version);
        setLastEditorModalOpen(true);
        return;
      }

      await proceedWithView(version);
    },
    [accessToken, selectedAgent, userClass],
  );

  const proceedWithView = async (version: AgentVersionResponse, isEdit?: boolean) => {
    if (!version.id || !accessToken) return;

    // Show transition loader with version number
    setAgentStateTransitionMessage(
      version.version === null || version.version === undefined
        ? version.last_locked_by_id === userClass?.userId || isEdit
          ? `Entering agent building mode...`
          : 'Going to draft agent (read-only)...'
        : `Fetching ${version.agent_template.live_agent_id === version.id && version.is_live && !version.experiment?.is_in_experiment ? 'your live agent' : `${version?.experiment?.is_in_experiment ? 'live experiment ' : ''}agent version ${version?.version}`}...`,
    );

    try {
      const agentVersion = await getAgent(
        accessToken,
        version.id,
        isDevMode,
        deriveFetchChannel(selectedAgent, channel),
      );

      // Update selected agent with the version data
      setSelectedAgent(agentVersion);

      // Navigate to the agent view page
      router.push(
        APP_ROUTES.AGENTS.DETAIL.TAB(activeFile.folder + '_' + activeFile.file, version.id),
      );

      // Hide loader after navigation (with a slight delay)
      setTimeout(() => {
        setAgentStateTransitionMessage('');
      }, 1000);
    } catch (error) {
      console.error('Failed to fetch agent version:', error);
      setAgentStateTransitionMessage('');
      toast({
        title: 'Error',
        description: 'Failed to fetch agent version',
        variant: 'destructive',
      });
    }
  };

  const handleCancelEdit = () => {
    setLastEditorModalOpen(false);
    setSelectedVersionForEdit(null);
  };

  const handleSaveBeforeEdit = async () => {
    if (!accessToken || !selectedAgent?.id) return;

    try {
      // Show transition loader
      setAgentStateTransitionMessage('Creating new read-only version...');

      // Create new version but don't make it live
      const response = await createNewAgentVersionAndMakeLive(
        accessToken,
        selectedAgent.id,
        fullName,
        false,
      );

      // Invalidate version history cache so the new version appears in the list
      queryClient.invalidateQueries({
        queryKey: [QUERY_KEYS.AGENT_VERSIONS],
        exact: false,
      });

      toast({
        title: 'Success',
        description: 'New read-only version created successfully',
        variant: 'default',
      });

      // Close the dialog
      setLastEditorModalOpen(false);

      // Now proceed with viewing the selected version
      if (selectedVersionForEdit) {
        await proceedWithView(selectedVersionForEdit);
      }
    } catch (error) {
      console.error('Failed to create new version:', error);
      setAgentStateTransitionMessage('');
      toast({
        title: 'Error',
        description: 'Failed to create new version',
        variant: 'destructive',
      });
    }
  };

  const confirmPublishVersion = useCallback(async () => {
    if (!selectedVersion || !accessToken) return;

    setPublishLoading(true);
    try {
      // Show transition loader
      setAgentStateTransitionMessage('Publishing agent...');

      // Call the publishAgent API
      const publishedAgent = await publishAgent(
        accessToken,
        selectedVersion.id as string,
        fullName,
      );

      // Wait 2 seconds before navigating
      setTimeout(() => {
        // Navigate to the agent edit page
        router.push(
          APP_ROUTES.AGENTS.DETAIL.TAB(
            activeFile.folder + '_' + activeFile.file,
            publishedAgent.id,
          ),
        );
        // Hide loader after navigation
        setTimeout(() => {
          setAgentStateTransitionMessage('');
        }, 500);
      }, 2000);

      // Update the selected agent with the returned response
      setSelectedAgent(publishedAgent);

      toast({
        title: 'Success',
        description: `Agent draft version has been published successfully`,
        variant: 'default',
      });
    } catch (error) {
      console.error('Failed to publish agent version:', error);
      setAgentStateTransitionMessage('');
      toast({
        title: 'Error',
        description: 'Failed to publish agent version',
        variant: 'destructive',
      });
    } finally {
      setPublishLoading(false);
      setPublishModalOpen(false);
    }
  }, [
    selectedVersion,
    accessToken,
    setSelectedAgent,
    toast,
    router,
    activeFile,
    setAgentStateTransitionMessage,
  ]);

  // Add a confirmViewVersion function to handle viewing after confirmation
  const confirmViewVersion = useCallback(async () => {
    if (!selectedVersion || !accessToken) return;

    setViewLoading(true);
    try {
      // Show transition loader with version number
      setAgentStateTransitionMessage(
        selectedVersion.version === null || selectedVersion.version === undefined
          ? selectedVersion.last_locked_by_id === userClass?.userId
            ? `Entering agent building mode...`
            : 'Going to draft agent (read-only)...'
          : `Fetching ${selectedVersion.agent_template.live_agent_id === selectedVersion.id && selectedVersion.is_live && !selectedVersion.experiment?.is_in_experiment ? 'your live agent' : `${selectedVersion?.experiment?.is_in_experiment ? 'live experiment ' : ''}agent version ${selectedVersion?.version}`}...`,
      );

      const agentVersion = await getAgent(
        accessToken,
        selectedVersion.id as string,
        isDevMode,
        deriveFetchChannel(selectedAgent, channel),
      );

      // Update selected agent with the version data
      setSelectedAgent(agentVersion);

      // Navigate to the agent view page
      router.push(
        APP_ROUTES.AGENTS.DETAIL.TAB(
          activeFile.folder + '_' + activeFile.file,
          selectedVersion.id as string,
        ),
      );

      // Hide loader after navigation (with a slight delay)
      setTimeout(() => {
        setAgentStateTransitionMessage('');
      }, 1000);
    } catch (error) {
      console.error('Failed to fetch agent version:', error);
      setAgentStateTransitionMessage('');
      toast({
        title: 'Error',
        description: 'Failed to fetch agent version',
        variant: 'destructive',
      });
    } finally {
      setViewLoading(false);
      setViewModalOpen(false);
    }
  }, [
    selectedVersion,
    accessToken,
    isDevMode,
    router,
    setSelectedAgent,
    setAgentStateTransitionMessage,
    toast,
  ]);

  // Memoize the version list UI to prevent re-renders
  const versionListUI = useMemo(() => {
    if (isVersionsPending) {
      return (
        <div className="flex justify-center items-center h-full">
          <p className="text-secondary">Loading versions...</p>
        </div>
      );
    }

    if (!versions || versions.length === 0) {
      return (
        <div className="text-center py-12 text-secondary">
          <p className="text-lg font-medium mb-1">No versions available</p>
          <p className="text-sm text-secondary">Create a new version to start tracking changes</p>
        </div>
      );
    }

    return (
      <div className="pb-2">
        {versions.map((version) => {
          const isDraftVersion = version?.version === null || version?.version === undefined;

          const isLiveVersion =
            (version.is_live && version?.experiment?.traffic_percentage === 100) ||
            (version.experiment && version.experiment?.traffic_percentage > 0);

          const lastPublishedDate = version?.last_published_date
            ? new Date(version.last_published_date).getTime()
            : 0;
          const lastEditedDate = version?.last_edited_date
            ? new Date(version.last_edited_date).getTime()
            : 0;
          const lastUpdatedDate = version?.updated_at ? new Date(version.updated_at).getTime() : 0;

          return (
            <div
              key={version.id}
              className={cn(
                `flex flex-col ${isDraftVersion ? 'p-3' : 'p-3'} rounded-lg mb-2 border border-border/50 transition-all`,
                version.id !== selectedAgent?.id &&
                  !(isMember && isDraftVersion) &&
                  'hover:bg-hover hover:border-border hover:cursor-pointer',
                version.id === selectedAgent?.id && 'bg-background-secondary border-border',
              )}
              onClick={() => handleViewVersion(version)}
            >
              <div className="flex justify-between items-center w-full">
                <div className="flex items-center">
                  <Body className="font-medium text-primary">
                    {isDraftVersion ? 'Current draft' : `v${version?.version}`}
                  </Body>
                  {isLiveVersion && (
                    <BodySmall className="ml-2 bg-green-500/20 text-green-400 px-2 py-0.5 rounded-full">
                      Live
                    </BodySmall>
                  )}
                  {version.experiment && version?.experiment?.traffic_percentage > 0 && (
                    <BodySmall className="ml-2 bg-purple-500/20 text-purple-400 px-2 py-0.5 rounded-full whitespace-nowrap flex-shrink-0">
                      Traffic: {version?.experiment?.traffic_percentage}%
                    </BodySmall>
                  )}
                  {/* Copy agent ID with truncated display */}
                  <button
                    onClick={(e) => handleCopyAgentId(e, version.id)}
                    className="flex items-center gap-1 group hover:text-primary hover:cursor-pointer ml-2 whitespace-nowrap flex-shrink-0"
                  >
                    <span className="text-xs text-secondary group-hover:text-primary truncate max-w-[3.5rem] sm:max-w-[4.5rem]">
                      <span className="sm:hidden">
                        {truncateString({
                          str: version.id,
                          length: 6,
                        })}
                      </span>
                      <span className="hidden sm:inline">
                        {truncateString({
                          str: version.id,
                          length: 10,
                        })}
                      </span>
                    </span>
                    <Copy className="h-3 w-3 text-secondary group-hover:text-primary flex-shrink-0" />
                  </button>
                  {/* Code dropdown for cURL commands */}
                  <DropdownMenu>
                    <DropdownMenuTrigger asChild>
                      <button
                        onClick={(e) => e.stopPropagation()}
                        className="flex items-center gap-1 group hover:text-primary hover:cursor-pointer ml-3"
                      >
                        <Code className="h-3 w-3 text-secondary group-hover:text-primary" />
                      </button>
                    </DropdownMenuTrigger>
                    <DropdownMenuContent align="start" className="w-56">
                      <DropdownMenuItem
                        onClick={(e) => handleCopyMakeCallCurl(e, version)}
                        className="cursor-pointer"
                      >
                        <div className="flex flex-col">
                          <span className="font-medium">Make Call cURL</span>
                        </div>
                      </DropdownMenuItem>
                      <DropdownMenuItem
                        onClick={(e) => handleCopyInitializeCallCurl(e, version)}
                        className="cursor-pointer"
                      >
                        <div className="flex flex-col">
                          <span className="font-medium">Initialize Call cURL</span>
                        </div>
                      </DropdownMenuItem>
                    </DropdownMenuContent>
                  </DropdownMenu>
                </div>
              </div>
              <div className="mt-1">
                {lastPublishedDate > lastEditedDate ? (
                  <div>
                    <BodySmall isSecondary={true}>
                      Last published {formatDate(version.last_published_date, true)}
                      {/* Ticket count display in top right */}
                      {version.ticket_count !== undefined && version.ticket_count !== null && (
                        <BodySmall className="text-secondary">
                          ; {formatNumber(version.ticket_count)} Tickets
                        </BodySmall>
                      )}
                    </BodySmall>
                    {version?.last_published_by_name?.trim() && (
                      <BodySmall isSecondary={true}>
                        {version?.last_published_by_name === AgentVersionUpdatedBy.SYSTEM_UPDATE
                          ? AgentVersionUpdatedBy.SYSTEM_UPDATE
                          : `by ${version.last_published_by_name}`}
                      </BodySmall>
                    )}
                  </div>
                ) : lastEditedDate > lastUpdatedDate ? (
                  <div>
                    <BodySmall isSecondary={true}>
                      Last updated {formatDate(version.last_edited_date, true)}
                      {/* Ticket count display in top right */}
                      {version.ticket_count !== undefined && version.ticket_count !== null && (
                        <BodySmall className="text-secondary">
                          ; {formatNumber(version.ticket_count)} Tickets
                        </BodySmall>
                      )}
                    </BodySmall>
                    {version?.last_edited_by_name?.trim() && (
                      <BodySmall isSecondary={true}>
                        {version?.last_edited_by_name === AgentVersionUpdatedBy.SYSTEM_UPDATE
                          ? AgentVersionUpdatedBy.SYSTEM_UPDATE
                          : `by ${version.last_edited_by_name}`}
                      </BodySmall>
                    )}
                  </div>
                ) : (
                  <div>
                    <BodySmall isSecondary={true}>
                      Last updated {formatDate(version.updated_at, true)}
                      {/* Ticket count display in top right */}
                      {version.ticket_count !== undefined && version.ticket_count !== null && (
                        <BodySmall className="text-secondary">
                          ; {formatNumber(version.ticket_count)} Tickets
                        </BodySmall>
                      )}
                    </BodySmall>
                    {version?.last_edited_by_name?.trim() && (
                      <BodySmall isSecondary={true}>
                        {version?.last_edited_by_name === AgentVersionUpdatedBy.SYSTEM_UPDATE
                          ? AgentVersionUpdatedBy.SYSTEM_UPDATE
                          : `by ${version.last_edited_by_name}`}
                      </BodySmall>
                    )}
                  </div>
                )}
                {isDraftVersion ? (
                  <BodySmall isSecondary={true} className="mt-2">
                    Continue editing your agent here. You may test draft agents before publishing.
                  </BodySmall>
                ) : isLiveVersion ? (
                  <BodySmall isSecondary={true} className="mt-2">
                    View your live agent as read-only here. Live agents are externally available.
                  </BodySmall>
                ) : null}
              </div>

              {/* Commit message */}
              {version.commit_message?.trim() && (
                <BodySmall isSecondary={true} className="italic mt-1">
                  {version.commit_message}
                </BodySmall>
              )}

              {/* Action buttons row - Select/Selected, Share Demo, Go Live */}
              <div className="flex items-center justify-between mt-3">
                <div className="flex items-center space-x-2">
                  {/* Select/Selected button */}
                  {(
                    version.version === null || version.version === undefined
                      ? selectedAgent?.version === null || selectedAgent?.version === undefined
                      : version.version === selectedAgent?.version
                  ) ? (
                    <Button
                      variant="ghost"
                      size="sm"
                      className="h-7 px-2.5 text-xs bg-blue-500/20 dark:bg-blue-500/30 text-blue-600 dark:text-blue-200 border border-blue-500/30 dark:border-blue-500/50 cursor-default hover:text-blue-600 dark:hover:text-blue-200"
                    >
                      Selected
                    </Button>
                  ) : (
                    <Button
                      variant="ghost"
                      size="sm"
                      className="h-7 px-2.5 text-xs hover:bg-hover"
                      onClick={(e) => {
                        e.stopPropagation();
                        handleViewVersion(version);
                      }}
                    >
                      Select
                    </Button>
                  )}
                </div>
                <div className="flex items-center space-x-2">
                  {/* Copy Web Link button for voice agents - Giga employees only */}
                  {isGigaEmployee &&
                    (selectedAgent?.agent_template?.agent_type === AgentType.VOICE ||
                      (selectedAgent?.agent_template?.agent_type === AgentType.MULTI_MODAL &&
                        channel === Channel.VOICE)) && (
                      <Button
                        variant="ghost"
                        size="sm"
                        className="h-7 px-2.5 text-xs hover:bg-hover"
                        onClick={(e) => handleCopyDemoUrl(e, version)}
                      >
                        Copy Web Link
                      </Button>
                    )}
                  {!isDraftVersion && (
                    <TooltipProvider>
                      {hasActiveExperiment ? (
                        <Tooltip>
                          <TooltipTrigger asChild>
                            <div>
                              <Button
                                className="h-7 px-2.5 text-xs hover:bg-hover"
                                variant="ghost"
                                size="sm"
                                onClick={(e) => {
                                  e.stopPropagation();
                                  handlePublishVersion(version);
                                }}
                                disabled={
                                  hasActiveExperiment ||
                                  isMember ||
                                  version.is_live ||
                                  version.experiment?.is_in_experiment ||
                                  version.has_policy_changes
                                }
                              >
                                Go Live
                              </Button>
                            </div>
                          </TooltipTrigger>
                          <TooltipContent side="left" className="px-3 py-1.5">
                            Pause your experiment to publish an individual agent
                          </TooltipContent>
                        </Tooltip>
                      ) : version.has_policy_changes ? (
                        <Tooltip>
                          <TooltipTrigger asChild>
                            <div>
                              <Button
                                className="h-7 px-2.5 text-xs hover:bg-hover"
                                variant="ghost"
                                size="sm"
                                onClick={(e) => {
                                  e.stopPropagation();
                                  handlePublishVersion(version);
                                }}
                                disabled={
                                  hasActiveExperiment ||
                                  isMember ||
                                  version.is_live ||
                                  version.experiment?.is_in_experiment ||
                                  version.has_policy_changes
                                }
                              >
                                Go Live
                              </Button>
                            </div>
                          </TooltipTrigger>
                          <TooltipContent
                            side="left"
                            className="mr-2 px-3 py-1.5 border max-w-[250px]"
                          >
                            Select this read-only agent, press edit agent, and rebuild in order to
                            publish this agent due to policy changes
                          </TooltipContent>
                        </Tooltip>
                      ) : (
                        <Button
                          className="h-7 px-2.5 text-xs hover:bg-hover"
                          variant="ghost"
                          size="sm"
                          onClick={(e) => {
                            e.stopPropagation();
                            handlePublishVersion(version);
                          }}
                          disabled={
                            hasActiveExperiment ||
                            isMember ||
                            version.is_live ||
                            version.experiment?.is_in_experiment ||
                            version.has_policy_changes
                          }
                        >
                          Go Live
                        </Button>
                      )}
                    </TooltipProvider>
                  )}
                </div>
              </div>
            </div>
          );
        })}
      </div>
    );
  }, [
    versions,
    isVersionsPending,
    handleEditVersion,
    handlePublishVersion,
    handleViewVersion,
    handleCopyAgentId,
    handleCopyDemoUrl,
    handleCopyMakeCallCurl,
    handleCopyInitializeCallCurl,
    selectedAgent,
    channel,
    isGigaEmployee,
  ]);

  return (
    <>
      <div className="flex flex-col w-full h-[calc(100vh-80px)] overflow-y-auto px-3 py-2">
        {versionListUI}
      </div>

      {/* Different Editor Warning Dialog */}
      <DifferentEditorWarningDialog
        isOpen={lastEditorModalOpen}
        onClose={() => setLastEditorModalOpen(false)}
        onCancel={handleCancelEdit}
        onContinue={async (isEdit: boolean, isSave: boolean) => {
          setLastEditorModalOpen(false);
          if (selectedVersionForEdit) {
            if (isEdit && accessToken) {
              await unlockAgent(accessToken, selectedVersionForEdit.id, fullName);
            }
            proceedWithView(selectedVersionForEdit, isEdit);
          }
        }}
        selectedAgent={selectedAgent}
      />

      {/* Publish Confirmation Modal */}
      <Dialog open={publishModalOpen} onOpenChange={setPublishModalOpen}>
        <DialogContent className="sm:max-w-[425px]">
          <DialogHeader>
            <DialogTitle className="text-xl font-bold">
              Publish v{selectedVersion?.version}
            </DialogTitle>
          </DialogHeader>
          <DialogDescription className="py-4">
            Publishing this version will make it go live and available to users. Your current draft
            will not be impacted.
          </DialogDescription>
          <DialogFooter>
            <Button
              variant="outline"
              onClick={() => setPublishModalOpen(false)}
              className="border-border"
              disabled={publishLoading}
            >
              Cancel
            </Button>
            <Button onClick={confirmPublishVersion} variant={'default'} disabled={publishLoading}>
              {publishLoading ? 'Publishing...' : 'Publish'}
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>

      {/* View Confirmation Modal */}
      <Dialog open={viewModalOpen} onOpenChange={setViewModalOpen}>
        <DialogContent className="sm:max-w-[425px]">
          <DialogHeader>
            <DialogTitle className="text-xl font-bold">
              {selectedVersion?.version === null || selectedVersion?.version === undefined
                ? 'View Draft'
                : `View v${selectedVersion?.version}`}
            </DialogTitle>
          </DialogHeader>
          <DialogDescription className="py-4">
            You have unsaved changes in your current draft. Continuing will lose these unsaved
            changes.
          </DialogDescription>
          <DialogFooter>
            <Button
              variant="outline"
              onClick={() => setViewModalOpen(false)}
              className="border-border"
              disabled={viewLoading}
            >
              Cancel
            </Button>
            <Button onClick={confirmViewVersion} variant="destructive" disabled={viewLoading}>
              {viewLoading ? 'Loading...' : 'View & lose changes'}
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>

      {/* Sticky Pagination */}
      {pagination && (
        <div className="sticky bottom-0 left-0 right-0 bg-background border-t border-border/30 px-3 py-2">
          <PaginationWrapper
            size={'sm'}
            currentPage={pagination.page}
            totalPages={pagination.total_pages}
            onPageChange={setCurrentPage}
            rowsPerPage={pagination.items_per_page}
            onRowsPerPageChange={() => {}}
            totalFiltered={pagination.total}
            totalUnfiltered={pagination.total_unfiltered}
            entitySingular="version"
            entityPlural="versions"
          />
        </div>
      )}
    </>
  );
};

// Memoize the entire VersionHistory component
const MemoizedVersionHistory = memo(VersionHistory);

// Main component
interface HistoryWindowProps {
  isHistoryVisible: boolean;
  onHistoryToggle: () => void;
}

const HistoryWindow = ({ isHistoryVisible, onHistoryToggle }: HistoryWindowProps) => {
  return (
    <Card className="h-full border-none rounded-none flex flex-col overflow-hidden">
      <HistoryWindowHeader isHistoryVisible={isHistoryVisible} onHistoryToggle={onHistoryToggle} />
      <div className="flex-1 overflow-hidden">
        <MemoizedVersionHistory onCloseHistoryPanel={onHistoryToggle} />
      </div>
    </Card>
  );
};

export default HistoryWindow;
