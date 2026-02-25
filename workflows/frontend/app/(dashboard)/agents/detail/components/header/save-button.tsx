import { Button } from '@/components/ui/button';
import {
  AlertTriangle,
  Check,
  ChevronDown,
  Edit,
  ExternalLink,
  HammerIcon,
  Loader2,
  RefreshCwIcon,
  SaveIcon,
  X,
} from 'lucide-react';
import {
  AgentApprovalDepartments,
  AgentApprovalStatus,
  AgentDetailFiles,
  AgentDetailFolders,
  SystemPromptStatus,
  Agent,
  AgentUserApproval,
} from '../../../types';
import { useAtomValue, useSetAtom } from 'jotai';
import { activeFileAtom, agentStateTransitionMessageAtom, selectedAgentAtom } from '@/jotai/agents';
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuTrigger,
} from '@/components/ui/dropdown-menu';
import {
  Dialog,
  DialogContent,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from '@/components/ui/dialog';
import { BodySmall } from '@/components/typography/brand';
import { useState, useEffect, useCallback } from 'react';
import {
  createNewAgentVersionAndMakeLive,
  updateAgent,
  generateCommitMessage,
  addApproval,
  removeApproval,
  requestApproval,
  resetApproval,
} from '../../../actions';
import { activeOrgTokenAtom, orgConfigsAtom } from '@/jotai/auth';
import { useRouter } from 'next/navigation';
import { APP_ROUTES } from '@/app/routes';
import { toast } from 'sonner';
import useGetFullName from '@/hooks/auth/useGetFullName';
import Diffs from '../sidebar/evaluation/diffs';
import { useAuthInfo } from '@propelauth/react';
import { isAgentEditingLocked } from '../../../utils/isAgentEditingLocked';
import useIsMemberRole from '@/hooks/auth/useIsMemberRole';
import { DiffSection } from '../../../types';
import { Skeleton } from '@/components/ui/skeleton';
import useIsLeastRole from '@/hooks/auth/useIsLeastRole';
import { AuthRole } from '@/types/auth';
import { useQueryClient } from '@tanstack/react-query';
import { QUERY_KEYS } from '../../../page.state';

interface SaveButtonProps {
  onStage: () => void;
  onEdit: () => void;
  onSaveBeforeEdit: () => void;
  isStaging: boolean;
  isAutoSaving: boolean;
  isAwaitingSave: boolean;
  setInitialAgentState: (agent: Agent | null | ((prev: Agent | null) => Agent | null)) => void;
}

export const SaveButton = ({
  onStage,
  onEdit,
  onSaveBeforeEdit,
  isStaging,
  isAutoSaving,
  isAwaitingSave,
  setInitialAgentState,
}: SaveButtonProps) => {
  const fullName = useGetFullName();
  const selectedAgent = useAtomValue(selectedAgentAtom);
  const setSelectedAgent = useSetAtom(selectedAgentAtom);
  const setAgentStateTransitionMessage = useSetAtom(agentStateTransitionMessageAtom);
  const isMember = useIsMemberRole();
  const orgConfigs = useAtomValue(orgConfigsAtom);

  const { userClass } = useAuthInfo();
  const isAgentLocked =
    selectedAgent && userClass ? isAgentEditingLocked(selectedAgent, userClass) : false;

  const activeFile = useAtomValue(activeFileAtom);
  const accessToken = useAtomValue(activeOrgTokenAtom);
  const router = useRouter();
  const queryClient = useQueryClient();

  const [publishLoading, setPublishLoading] = useState(false);
  const hasUnstagedChanges = selectedAgent?.policies?.has_policy_changes;

  const isAdmin = useIsLeastRole(AuthRole.ADMIN);

  const hasPolicyDiffs = (selectedAgent?.policies?.diffs?.length ?? 0) > 0;

  // Helper function to get the operations department data
  const getOperationsDepartment = () => {
    return (
      selectedAgent?.approval_info?.departments?.find(
        (dept: { department: string }) => dept.department === AgentApprovalDepartments.OPERATIONS,
      ) || selectedAgent?.approval_info?.departments?.[0]
    ); // Fallback to first department
  };

  // Get the operations department data
  const operationsDepartment = getOperationsDepartment();

  // Check if current user has already approved this agent
  const hasUserApproved = operationsDepartment?.approvals?.some(
    (approval: AgentUserApproval) => approval.user_id === userClass?.userId,
  );

  // Check if current user is the one who requested approval
  const isCurrentUserRequestor =
    selectedAgent?.approval_info?.approval_requested_by_id === userClass?.userId;

  // Check if agent can go live (approval threshold met or threshold is 0)
  const canGoLive =
    operationsDepartment?.approval_threshold_count === 0 ||
    (operationsDepartment?.current_approval_count || 0) >=
      (operationsDepartment?.approval_threshold_count || 0);

  // Check if approval is needed (threshold > 0 and status is none)
  const needsApprovalRequest =
    (operationsDepartment?.approval_threshold_count || 0) > 0 &&
    selectedAgent?.approval_info?.status === AgentApprovalStatus.NONE;

  // Check if approval is pending
  const isApprovalPending = selectedAgent?.approval_info?.status === AgentApprovalStatus.PENDING;

  // diff sections and commit message state
  const [diffSections, setDiffSections] = useState<DiffSection[]>([]);
  const [commitMessage, setCommitMessage] = useState<string>('');
  const [commitLoading, setCommitLoading] = useState(false);

  // Generate commit message whenever diffSections change
  useEffect(() => {
    const fetchCommitMessage = async () => {
      if (!accessToken || !selectedAgent || diffSections.length === 0) {
        setCommitMessage('');
        setCommitLoading(false);
        return;
      }

      try {
        setCommitLoading(true);
        const message = await generateCommitMessage(
          accessToken,
          selectedAgent.agent_template?.name || selectedAgent.name,
          diffSections,
        );
        setCommitMessage(message);
      } catch (error) {
        console.error('Failed to generate commit message:', error);
      } finally {
        setCommitLoading(false);
      }
    };

    fetchCommitMessage();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [diffSections, accessToken]);

  const getPublishTooltipText = () => {
    if ((selectedAgent?.policies?.diffs?.length ?? 0) > 0) {
      return 'You must resolve all suggestions before publishing or rebuilding this agent.';
    } else if (hasUnstagedChanges) {
      return 'Stage your changes to test this agent before publishing.';
    } else if (
      selectedAgent?.policies?.system_prompt_status === SystemPromptStatus.PENDING_POLICY_QUESTIONS
    ) {
      return 'You may publish this agent version after answering the pending policy questions.';
    } else if (selectedAgent?.policies?.system_prompt_status === SystemPromptStatus.ERROR) {
      return 'You may publish this agent version after resolving this error. Please contact Giga if rebuilding this agent continues to fail.';
    } else if (
      selectedAgent?.policies?.system_prompt_status === SystemPromptStatus.PENDING_MARKDOWN_DIFFS
    ) {
      return 'You may publish this agent version after resolving policy diffs.';
    } else if (selectedAgent?.policies?.system_prompt_status === SystemPromptStatus.PROCESSING) {
      return 'You may publish this agent version after we finish processing the agent. This typically takes less than 1 minute, but may take up to 5 minutes.';
    } else if (
      selectedAgent?.policies?.system_prompt_status === SystemPromptStatus.REVIEWING_POLICY_ANSWERS
    ) {
      return 'You may publish this agent version after our system finishes reviewing your policy answers.';
    } else if (selectedAgent?.agent_template?.is_an_experiment_active) {
      return 'You must pause your active experiment before making this agent live.';
    } else if (needsApprovalRequest && !canGoLive) {
      return `This agent requires ${operationsDepartment?.approval_threshold_count || 0} approval(s) before going live. Click "Request approval" to submit for review.`;
    } else if (isApprovalPending && isCurrentUserRequestor) {
      return `You have requested approval for this agent. ${operationsDepartment?.current_approval_count || 0}/${operationsDepartment?.approval_threshold_count || 0} approvals received.`;
    } else if (isApprovalPending && !isCurrentUserRequestor) {
      return `Approval requested by ${selectedAgent?.approval_info?.approval_requested_by_name || 'another user'}. ${operationsDepartment?.current_approval_count || 0}/${operationsDepartment?.approval_threshold_count || 0} approvals received.`;
    } else if (canGoLive && needsApprovalRequest) {
      return `${operationsDepartment?.current_approval_count || 0}/${operationsDepartment?.approval_threshold_count || 0} approvals received. This agent is ready to go live.`;
    }

    return 'This agent version is in draft. Only changes to policies require rebuilding the agent. Publishing new versions do not make them live if you are running any experiments.';
  };

  const isPublishDisabled =
    [
      SystemPromptStatus.PENDING_POLICY_QUESTIONS,
      SystemPromptStatus.ERROR,
      SystemPromptStatus.PENDING_MARKDOWN_DIFFS,
      SystemPromptStatus.PROCESSING,
      SystemPromptStatus.REVIEWING_POLICY_ANSWERS,
    ].includes(selectedAgent?.policies?.system_prompt_status || SystemPromptStatus.NONE) ||
    hasUnstagedChanges ||
    (selectedAgent?.policies?.diffs?.length ?? 0) > 0;

  const handlePublish = async (markAsLive: boolean) => {
    if (!selectedAgent || !accessToken || isPublishDisabled) return;

    setPublishLoading(true);
    try {
      await updateAgent(accessToken, fullName, selectedAgent, false);

      // Show transition loader
      if (markAsLive) {
        setAgentStateTransitionMessage('Going live...');
      } else {
        setAgentStateTransitionMessage('Creating new unpublished agent version...');
      }

      // Call the publishAgent API
      const publishedAgent = await createNewAgentVersionAndMakeLive(
        accessToken,
        selectedAgent.id as string,
        fullName,
        markAsLive,
        commitMessage,
      );

      // Wait 2 seconds before navigating
      setTimeout(() => {
        // Navigate to the agent edit page
        router.push(
          APP_ROUTES.AGENTS.DETAIL.TAB(
            AgentDetailFolders.POLICIES + '_' + AgentDetailFiles.RULES,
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
      // Reset initial state to the newly published agent so autosave diffs are clean
      setInitialAgentState(publishedAgent);

      // Invalidate version history cache so the new version appears in the list
      queryClient.invalidateQueries({
        queryKey: [QUERY_KEYS.AGENT_VERSIONS],
        exact: false,
      });

      if (markAsLive) {
        toast.success('Agent draft version has been published successfully');
      } else {
        toast.success('New unpublished agent version has been created successfully');
      }
    } catch (error) {
      setAgentStateTransitionMessage('');
      console.error('Failed to publish agent version:', error);
      toast.error(`${error}`, {
        duration: 5000, // 5 seconds
      });
    } finally {
      setPublishLoading(false);
    }
  };

  const handleAddApproval = async () => {
    if (!selectedAgent || !accessToken) return;

    setPublishLoading(true);
    try {
      // Call the addApproval API
      const updatedAgent = await addApproval(accessToken, selectedAgent.id as string, fullName);

      // Update the selected agent locally with the returned response
      setSelectedAgent(updatedAgent);
      // Update only the approval_info field in the initial state to prevent auto-save from triggering
      setInitialAgentState((prev) => {
        if (!prev) return updatedAgent;
        return {
          ...prev,
          approval_info: updatedAgent.approval_info,
        };
      });

      toast.success('Approval added successfully');
    } catch (error) {
      console.error('Failed to add approval:', error);
      toast.error(`${error}`);
    } finally {
      setPublishLoading(false);
    }
  };

  const handleRemoveApproval = async () => {
    if (!selectedAgent || !accessToken) return;

    setPublishLoading(true);
    try {
      // Call the removeApproval API
      const updatedAgent = await removeApproval(accessToken, selectedAgent.id as string);

      // Update the selected agent locally with the returned response
      setSelectedAgent(updatedAgent);
      // Update only the approval_info field in the initial state to prevent auto-save from triggering
      setInitialAgentState((prev) => {
        if (!prev) return updatedAgent;
        return {
          ...prev,
          approval_info: updatedAgent.approval_info,
        };
      });

      toast.success('Approval removed successfully');
    } catch (error) {
      console.error('Failed to remove approval:', error);
      toast.error(`${error}`);
    } finally {
      setPublishLoading(false);
    }
  };

  const handleRequestApproval = async () => {
    if (!selectedAgent || !accessToken) return;

    setPublishLoading(true);
    try {
      // Call the requestApproval API
      const updatedAgent = await requestApproval(accessToken, selectedAgent.id as string, fullName);

      // Update the selected agent locally with the returned response
      setSelectedAgent(updatedAgent);
      // Update only the approval_info field in the initial state to prevent auto-save from triggering
      setInitialAgentState((prev) => {
        if (!prev) return updatedAgent;
        return {
          ...prev,
          approval_info: updatedAgent.approval_info,
        };
      });

      toast.success('Approval request submitted successfully');
    } catch (error) {
      console.error('Failed to request approval:', error);
      toast.error(`${error}`);
    } finally {
      setPublishLoading(false);
    }
  };

  const handleResetApproval = async () => {
    if (!selectedAgent || !accessToken) return;

    setPublishLoading(true);
    try {
      // Call the resetApproval API
      const updatedAgent = await resetApproval(accessToken, selectedAgent.id as string);

      // Update the selected agent locally with the returned response
      setSelectedAgent(updatedAgent);
      // Update only the approval_info field in the initial state to prevent auto-save from triggering
      setInitialAgentState((prev) => {
        if (!prev) return updatedAgent;
        return {
          ...prev,
          approval_info: updatedAgent.approval_info,
        };
      });

      toast.success('Approval request cancelled successfully');
    } catch (error) {
      console.error('Failed to reset approval:', error);
      toast.error(`${error}`);
    } finally {
      setPublishLoading(false);
    }
  };

  return (
    <div className="flex">
      {isAgentLocked ? (
        <Button variant="default" size="sm" onClick={onEdit} disabled={isMember}>
          <Edit />
          <span className="flex gap-2 items-center">Edit agent</span>
        </Button>
      ) : (
        <DropdownMenu>
          <DropdownMenuTrigger>
            <Button variant="default" size="sm">
              <span className="flex gap-2 items-center">
                {selectedAgent?.policies?.system_prompt_status ===
                  SystemPromptStatus.PENDING_POLICY_QUESTIONS &&
                activeFile.file === 'policy_questions'
                  ? 'Submit responses'
                  : isApprovalPending && !canGoLive
                    ? 'Awaiting approvals'
                    : 'Deploy agent'}
              </span>
              <ChevronDown className="h-4 w-4" />
            </Button>
          </DropdownMenuTrigger>
          <DropdownMenuContent align="end" className="w-[600px] p-2">
            <div className="flex items-center justify-between">
              <div className="flex items-center gap-2">
                <div className="h-2 w-2 rounded-full bg-blue-400 shadow-glow-blue"></div>
                <BodySmall>Draft</BodySmall>
              </div>
            </div>
            <BodySmall isSecondary={true} className="text-yellow-300/80">
              <div className="flex items-start gap-1">
                <AlertTriangle className="h-4 w-4 text-yellow-300/80 transform translate-y-0.5" />
                {getPublishTooltipText()}
              </div>
            </BodySmall>

            <div className="mt-4 border-t pt-4 max-h-[400px] overflow-y-auto">
              {/* Commit Message Preview */}
              {commitLoading ? (
                <div className="mb-4 space-y-1">
                  <BodySmall className="font-semibold mb-1">Commit message</BodySmall>
                  <Skeleton className="h-4 w-full bg-skeleton" />
                </div>
              ) : (
                <div className="mb-4">
                  <BodySmall className="font-semibold mb-1">Commit message (optional)</BodySmall>
                  <input
                    type="text"
                    value={commitMessage}
                    onChange={(e) => setCommitMessage(e.target.value)}
                    className="w-full border px-2 py-1 text-xs bg-transparent rounded focus:outline-none"
                    placeholder="Describe the changes in one line"
                  />
                </div>
              )}

              <Diffs hideHeader previewMode onDiffsChange={(diffs) => setDiffSections(diffs)} />
            </div>

            {selectedAgent?.agent_template?.live_agent_id &&
              selectedAgent?.approval_info &&
              !selectedAgent?.approval_info?.departments?.some(
                (dept: any) => (dept.approval_threshold_count || 0) > 0,
              ) && (
                <div>
                  <button
                    onClick={() => handlePublish(false)}
                    disabled={
                      isAwaitingSave ||
                      publishLoading ||
                      isAutoSaving ||
                      isPublishDisabled ||
                      (selectedAgent?.policies?.diffs?.length ?? 0) > 0
                    }
                    className="flex items-center text-xs text-secondary underline hover:text-primary hover:cursor-pointer disabled:text-secondary disabled:cursor-not-allowed pt-4"
                  >
                    <SaveIcon className="w-4 h-4 mr-1" />
                    Create new unpublished version
                  </button>
                </div>
              )}
            <div className="mt-2 border-t flex gap-2">
              {/* Only show rebuild button if not approval pending or if user is the requestor */}
              {!isApprovalPending && !hasUserApproved && (
                <Button
                  size="sm"
                  variant="default"
                  className="w-full mt-3"
                  onClick={onStage}
                  disabled={
                    isAwaitingSave ||
                    isAutoSaving ||
                    (selectedAgent?.policies?.diffs?.length ?? 0) > 0 ||
                    (!hasUnstagedChanges &&
                      selectedAgent?.policies?.system_prompt_status !== SystemPromptStatus.ERROR)
                  }
                >
                  {isStaging ? (
                    <>
                      <Loader2 className="h-4 w-4 animate-spin mr-1" />
                      {selectedAgent?.policies?.system_prompt_status ===
                        SystemPromptStatus.PENDING_POLICY_QUESTIONS &&
                      activeFile.file === 'policy_questions'
                        ? 'Submitting...'
                        : 'Rebuilding...'}
                    </>
                  ) : (
                    <>
                      <HammerIcon className="h-4 w-4" />
                      {selectedAgent?.policies?.system_prompt_status ===
                        SystemPromptStatus.PENDING_POLICY_QUESTIONS &&
                      activeFile.file === 'policy_questions'
                        ? 'Submit responses'
                        : 'Rebuild'}
                    </>
                  )}
                </Button>
              )}

              {/* Approve button - only show if approval is pending and user is not a member and not the requestor */}
              {isApprovalPending && !isCurrentUserRequestor && !hasUserApproved && (
                <Button
                  size="sm"
                  variant="default"
                  className="w-full mt-3"
                  onClick={handleAddApproval}
                  disabled={
                    isAwaitingSave ||
                    publishLoading ||
                    isAutoSaving ||
                    hasUnstagedChanges ||
                    isMember ||
                    (selectedAgent?.policies?.diffs?.length ?? 0) > 0
                  }
                >
                  {publishLoading ? (
                    <Loader2 className="h-4 w-4 animate-spin mr-1" />
                  ) : (
                    <Check className="h-4 w-4 mr-1" />
                  )}
                  {publishLoading ? 'Adding approval...' : 'Approve'}
                </Button>
              )}

              {/* Remove approval button - only show if user has approved */}
              {hasUserApproved && !isCurrentUserRequestor && (
                <Button
                  size="sm"
                  variant="default"
                  className="w-full mt-3"
                  onClick={handleRemoveApproval}
                  disabled={
                    isAwaitingSave ||
                    publishLoading ||
                    isAutoSaving ||
                    hasUnstagedChanges ||
                    isMember ||
                    (selectedAgent?.policies?.diffs?.length ?? 0) > 0
                  }
                >
                  {publishLoading && !canGoLive ? (
                    <Loader2 className="h-4 w-4 animate-spin mr-1" />
                  ) : (
                    <X className="h-4 w-4 mr-1" />
                  )}
                  {publishLoading ? 'Removing approval...' : 'Remove approval'}
                </Button>
              )}

              {/* Unrequest Review button - only show if approval is pending and user is the requestor */}
              {isApprovalPending && isCurrentUserRequestor && (
                <Button
                  size="sm"
                  variant="default"
                  className="w-full mt-3"
                  onClick={handleResetApproval}
                  disabled={
                    isAwaitingSave ||
                    publishLoading ||
                    isAutoSaving ||
                    hasUnstagedChanges ||
                    isMember ||
                    (selectedAgent?.policies?.diffs?.length ?? 0) > 0
                  }
                >
                  {publishLoading ? (
                    <Loader2 className="h-4 w-4 animate-spin mr-1" />
                  ) : (
                    <X className="h-4 w-4 mr-1" />
                  )}
                  {publishLoading ? 'Cancelling request...' : 'Cancel request'}
                </Button>
              )}

              {/* Go live button - show if not approval pending, or if user is requestor, or if approval is approved and user is not a member */}
              {/* {(isApprovalPending || canGoLive) && !isMember && ( */}
              <Button
                size="sm"
                variant="default"
                className="w-full mt-3"
                disabled={
                  isAwaitingSave ||
                  (!canGoLive && !needsApprovalRequest) ||
                  publishLoading ||
                  hasUnstagedChanges ||
                  isAutoSaving ||
                  isPublishDisabled ||
                  (isApprovalPending && isCurrentUserRequestor && !canGoLive) ||
                  selectedAgent?.agent_template?.is_an_experiment_active
                }
                onClick={() => {
                  if (needsApprovalRequest && !canGoLive) {
                    handleRequestApproval();
                  } else {
                    handlePublish(true);
                  }
                }}
              >
                {publishLoading ? (
                  <Loader2 className="h-4 w-4 animate-spin mr-1" />
                ) : (
                  <ExternalLink className="h-4 w-4 mr-1" />
                )}
                {publishLoading
                  ? needsApprovalRequest && !canGoLive
                    ? 'Requesting approval...'
                    : 'Going live...'
                  : needsApprovalRequest
                    ? 'Request approval'
                    : 'Go live'}
              </Button>
              {/* )} */}
            </div>
          </DropdownMenuContent>
        </DropdownMenu>
      )}
    </div>
  );
};
