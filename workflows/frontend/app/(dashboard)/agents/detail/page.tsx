'use client';

import {
  getAgent,
  getAllAgentTemplates,
  updateAgent,
  copyAgentToDraft,
  createNewAgentVersionAndMakeLive,
  unlockAgent,
} from '../actions';
import { useQueryClient } from '@tanstack/react-query';
import { QUERY_KEYS } from '../page.state';
import {
  AgentType,
  Agent,
  SystemPromptStatus,
  ContradictionStatus,
  AgentApprovalStatus,
  AgentDetailFiles,
} from '../types';
import type { AppPartialBlock } from '@/lib/blocknote/schema';
import { AgentHeader } from './components/header/agent-header';
import LitmusTestResults from './components/sidebar/evaluation/litmus-test-results';
import LitmusTestCases from './components/sidebar/evaluation/litmus-test-cases';
import Loading from '@/app/components/base/loading';
import { setReasoningAgentsAvailable } from '@/app/state/playgroundSlice';
import { Card } from '@/components/ui/card';
import { activeOrgTokenAtom } from '@/jotai/auth';
import { getStoredRecentlyViewedAgent, storeRecentlyViewedAgent } from '@/utils/storage';
import { deriveFetchChannel } from '../utils/deriveChannel';
import { useAtom, useAtomValue } from 'jotai';
import { useSearchParams, useRouter } from 'next/navigation';
import { useState, useEffect, useRef, useCallback, useMemo } from 'react';
import { useDispatch } from 'react-redux';
import { toast } from 'sonner';
import {
  activeFileAtom,
  agentStateTransitionMessageAtom,
  selectedChannelAtom,
  isDevModeAtom,
  selectedAgentAtom,
  isChannelSwitchingAtom,
} from '@/jotai/agents';
import { agentDefaultFileList } from '@/lists/agents/agentDetailDefaultFileList';
import { SystemPrompt } from './components/sidebar/dev-mode/model/components/system-prompt';
import { KnowledgeOverview } from './components/sidebar/data-sources/knowledge-base/components/knowledge-overview';
import { ActionsOverview } from './components/sidebar/data-sources/actions/components/actions-overview';
import { GeneralSettings } from './components/sidebar/personalization/personality';
import { ConversationConfig } from './components/sidebar/personalization/conversation';
import { IdentityConfigEditor } from './components/sidebar/personalization/identities/identity-config';
import Guardrails from './components/sidebar/dev-mode/guardrails/guardrails';
import CodeBlockEditor from './components/sidebar/advanced/code-block-editor';
import Reasoning from './components/sidebar/reasoning/reasoning';
import ScenarioEditor from './components/sidebar/policies/scenario-editor';
import { PhoneConfig } from './components/sidebar/personalization/phone-config';
import PolicyQuestions from './components/sidebar/policies/policy-questions';
import * as deepDiff from 'deep-diff';
import { getVariableStoreKeys } from '@/lib/blocknote/schema';
import { AuthRole } from '@/types/auth';
import { withProtectedRoute } from '@/hooks/auth/withProtectedRoute';
import GlobalVariables from './components/sidebar/advanced/global_variables';
import InitializationCode from './components/sidebar/advanced/initialization_code';
import PostConversationCode from './components/sidebar/advanced/post_conversation_code';
import ProcessingCode from './components/sidebar/dev-mode/processing-code';
import RecordingConfiguration from './components/sidebar/dev-mode/recording-config/recording-config';
import MCPConfigPanel from './components/sidebar/dev-mode/mcp-config';
import RepeatSessionConfiguration from './components/sidebar/dev-mode/repeat-session-config';
import SessionAnalysisConfiguration from './components/sidebar/dev-mode/session-analysis-config/session-analysis-config';
import { LoadingOverlay } from './components/common/loading-overlay';
import { APP_ROUTES } from '@/app/routes';
import {
  Dialog,
  DialogContent,
  DialogHeader,
  DialogTitle,
  DialogDescription,
  DialogFooter,
} from '@/components/ui/dialog';
import { Button } from '@/components/ui/button';
import { Tooltip, TooltipContent, TooltipProvider, TooltipTrigger } from '@/components/ui/tooltip';
import { useAutoSave } from '../hooks/useAutoSave';
import { MarkdownEditor } from '@/components/Markdown/DynamicEditor';
import Experiments from './components/sidebar/evaluation/experiments';
import SupportingDocsEditor from './components/sidebar/policies/supporting-docs-editor';
import { useDuplicateAgent } from '../page.state';
import useGetFullName from '@/hooks/auth/useGetFullName';
import { useAuthInfo } from '@propelauth/react';
import { DifferentEditorWarningDialog } from './components/dialogs/different-editor-warning-dialog';
import { getAvailableActions } from '@/app/(dashboard)/agents/utils/getAvailableActions';
import Diffs from './components/sidebar/evaluation/diffs';
import { applyRedStylingToOldBlocks } from '@/components/Markdown/utils/applyRedStylingToBlocks';
import { removeOldBlocks } from '@/components/Markdown/utils/removeOldBlocks';
import { insertBlockInPolicy } from '@/components/Markdown/utils/insertBlockInPolicy';
import TestSuiteRuns from './components/sidebar/evaluation/test-suite-runs';
import ChangelogTimeline from './components/sidebar/evaluation/changelog-timeline';
import { isAgentEditingLocked } from '../utils/isAgentEditingLocked';

// Create a union type for all diff types
type Diff<T, U> = deepDiff.Diff<T, U>;

const AgentTabController = () => {
  const isDevMode = useAtomValue(isDevModeAtom);
  const fullName = useGetFullName();
  const { userClass } = useAuthInfo();
  const [versionHistoryOpen, setVersionHistoryOpen] = useState(false);
  const [isLoading, setIsLoading] = useState(true);
  const [isStaging, setIsStaging] = useState(false);
  const [initialAgentState, setInitialAgentState] = useState<Agent | null>(null);
  const [isDemoVisible, setIsDemoVisible] = useState<boolean>(true);
  const [isDuplicating, setIsDuplicating] = useState<boolean>(false);
  const [agentStateTransitionMessage, setAgentStateTransitionMessage] = useAtom(
    agentStateTransitionMessageAtom,
  );

  // Add state to track if we're viewing a historical version
  const [isHistoricalVersion, setIsHistoricalVersion] = useState(false);

  const accessToken = useAtomValue(activeOrgTokenAtom);
  const [selectedAgent, setSelectedAgent] = useAtom(selectedAgentAtom);
  const channel = useAtomValue(selectedChannelAtom);

  const availableActions = getAvailableActions(selectedAgent);

  const searchParams = useSearchParams();
  const router = useRouter();
  const queryClient = useQueryClient();
  const agentIdFromParams = searchParams.get('agentId');
  const [agentId, setAgentId] = useState<string>(agentIdFromParams || '');
  const activeFile = useAtomValue(activeFileAtom);
  const { isAutoSaving, isAwaitingSave, triggerAutoSave, hasSaveError } = useAutoSave(
    selectedAgent!,
    accessToken,
    updateAgent,
  );
  const [isChannelSwitching, setIsChannelSwitching] = useAtom(isChannelSwitchingAtom);
  const isAgentLocked =
    selectedAgent && userClass ? isAgentEditingLocked(selectedAgent, userClass) : false;

  const dispatch = useDispatch();
  const duplicateAgent = useDuplicateAgent();

  // Store previous values to detect changes
  const prevTokenRef = useRef(accessToken);
  const prevAgentIdRef = useRef(agentId);

  // Add state for edit confirmation dialog
  const [editConfirmModalOpen, setEditConfirmModalOpen] = useState(false);
  const [lastEditorModalOpen, setLastEditorModalOpen] = useState(false);
  const [overwriteDraftModalOpen, setOverwriteDraftModalOpen] = useState(false);

  const hasAccessToken = useMemo(() => Boolean(accessToken), [accessToken]);

  // Keep local agentId in sync with the URL query param. This ensures that after navigation
  // (e.g., after publishing), subsequent fetches use the agentId in the URL and avoid mismatch.
  useEffect(() => {
    const idFromUrl = searchParams.get('agentId') || '';
    if (idFromUrl && idFromUrl !== agentId) {
      setAgentId(idFromUrl);
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [searchParams]);
  useEffect(() => {
    async function fetchAgent() {
      if (!accessToken || !agentId) {
        return;
      }

      try {
        setIsLoading(true);
        const channelParam = selectedAgent ? deriveFetchChannel(selectedAgent, channel) : undefined;
        let agentV2 = await getAgent(accessToken, agentId, isDevMode, channelParam);

        prevTokenRef.current = accessToken;
        prevAgentIdRef.current = agentId;

        setSelectedAgent(agentV2 as any);
        // Reset initial state to fetched agent, so diff baseline matches shaped payload
        setInitialAgentState(agentV2);
        setIsChannelSwitching(false);

        // Determine if this is a historical version (not draft or latest)
        const isHistorical =
          agentV2?.id !== agentV2?.agent_template?.draft_agent_id &&
          agentV2?.id !== agentV2?.agent_template?.latest_version;

        setIsHistoricalVersion(isHistorical);
      } catch (error) {
        console.error('Failed to load agent:', error);
        toast.error('Failed to load agent');
      } finally {
        setIsLoading(false);

        // Clear transition message if it exists
        if (agentStateTransitionMessage) {
          setTimeout(() => {
            setAgentStateTransitionMessage('');
          }, 2000);
        }
        // Always end channel-switch guard even if fetch fails or skips early
        setIsChannelSwitching(false);
      }
    }

    fetchAgent();

    async function fetchReasoningAgents() {
      if (!accessToken) return;
      try {
        const data = await getAllAgentTemplates(accessToken);
        const reasoningAgents = data.agent_templates.filter(
          (agent) => agent.agent_type === AgentType.REASONING,
        );

        dispatch(setReasoningAgentsAvailable({ agents: reasoningAgents }));
      } catch (error) {
        console.error('Error fetching reasoning agents:', error);
      }
    }

    fetchReasoningAgents();
  }, [agentId, hasAccessToken, isDevMode, channel]);

  useEffect(() => {
    if (selectedAgent?.name) {
      document.title = `${selectedAgent.name} | Giga`;
    }
  }, [selectedAgent]);

  const handleStage = useCallback(async () => {
    if (!accessToken || !selectedAgent) return;

    setIsStaging(true);
    try {
      const updatedAgent = await updateAgent(
        accessToken,
        fullName,
        selectedAgent,
        false,
        deriveFetchChannel(selectedAgent, channel),
      );

      setSelectedAgent(updatedAgent as any);
      setInitialAgentState(updatedAgent);

      toast.success('Agent staged successfully');
    } catch (error: any) {
      console.error('Failed to rebuild agent:', error);
      toast.error(error.toString(), {
        duration: 5000, // 5 seconds
      });
    } finally {
      setIsStaging(false);
    }
  }, [accessToken, selectedAgent, setSelectedAgent, setInitialAgentState, setIsStaging]);

  const proceedWithEdit = async ({
    agent,
    isEdit,
    isSave,
  }: {
    agent?: Agent;
    isEdit?: boolean;
    isSave?: boolean;
  }) => {
    const agentId = agent ? agent.id : selectedAgent?.agent_template?.draft_agent_id;

    if (!agentId || !accessToken) return;

    // Regular edit flow for current version
    // First set the agentId
    setAgentId(agentId);

    // Ensure URL reflects the target draft/version when entering edit mode
    // to keep behavior consistent with History window navigation.
    try {
      router.push(APP_ROUTES.AGENTS.DETAIL.TAB(activeFile.folder + '_' + activeFile.file, agentId));
    } catch (e) {
      // no-op: if push fails, continue with fetch so state still updates
    }

    if (isSave && selectedAgent?.agent_template?.draft_agent_id) {
      try {
        await createNewAgentVersionAndMakeLive(
          accessToken,
          selectedAgent.agent_template.draft_agent_id,
          fullName,
          false,
        );
        // Invalidate version history cache so the new version appears in the list
        queryClient.invalidateQueries({
          queryKey: [QUERY_KEYS.AGENT_VERSIONS],
          exact: false,
        });
      } catch (e) {
        toast.error('Unable to save a new unpublished version.');
        return;
      }
    }

    // Show transition message

    if (isEdit) {
      setAgentStateTransitionMessage('Entering agent building mode...');
      try {
        await unlockAgent(accessToken, agentId, fullName);
      } catch (e) {
        if (!isAgentLocked) {
          toast.error('Failed to unlock agent. Please try again.');
        }
      }
    } else {
      setAgentStateTransitionMessage('Going to draft agent (read-only)...');
    }

    // Only fetch if explicitly requested
    await fetchAgent(agentId);
  };

  const handleEdit = async () => {
    if (!accessToken || !selectedAgent?.id) return;

    // Check if we're editing the live agent or a historical agent
    if (!selectedAgent.is_live && !selectedAgent.is_draft) {
      // Show confirmation dialog for historical version
      setEditConfirmModalOpen(true);
      return;
    }

    const isAgentLocked =
      selectedAgent.user_logs?.last_locked_by_id &&
      selectedAgent.user_logs.last_locked_by_id !== userClass?.userId;

    // Check if the last editor was someone else
    if (isAgentLocked) {
      // Show last editor confirmation dialog
      setLastEditorModalOpen(true);
      return;
    }

    // Check if we're editing a live agent that has an existing draft
    if (selectedAgent.is_live && selectedAgent.agent_template?.draft_agent_id) {
      // Show overwrite draft confirmation dialog
      setOverwriteDraftModalOpen(true);
      return;
    }

    // Need to fetch when going from live to draft
    // Can pass isEdit as false since the last locked_by_id is the current user
    await proceedWithEdit({ agent: undefined, isEdit: isAgentLocked ? false : true });
  };

  const handleCancelEdit = async () => {
    setLastEditorModalOpen(false);
    // Show transition message
    setAgentStateTransitionMessage('Returning to live agent...');

    if (!selectedAgent?.agent_template?.live_agent_id) return;

    // Fetch the live agent version
    await fetchAgent(selectedAgent.agent_template.live_agent_id);

    setTimeout(() => {
      setAgentStateTransitionMessage('');
    }, 2000);
  };

  const handleSaveBeforeEdit = async () => {
    if (!accessToken || !selectedAgent?.id) return;

    try {
      // Show transition loader
      setAgentStateTransitionMessage('Creating new read-only version...');

      // Create new version but don't make it live
      await createNewAgentVersionAndMakeLive(
        accessToken,
        selectedAgent.agent_template?.draft_agent_id,
        fullName,
        false,
      );

      // Invalidate version history cache so the new version appears in the list
      queryClient.invalidateQueries({
        queryKey: [QUERY_KEYS.AGENT_VERSIONS],
        exact: false,
      });

      // If we're already in the draft agent, just unlock it and fetch it
      if (selectedAgent.is_draft) {
        await unlockAgent(accessToken, selectedAgent.id, fullName);
        const response = await getAgent(
          accessToken,
          selectedAgent.id,
          isDevMode,
          deriveFetchChannel(selectedAgent, channel),
        );
        setSelectedAgent(response);
        setInitialAgentState(response);
        setLastEditorModalOpen(false);
        setAgentStateTransitionMessage('');
        return;
      }

      const response = await copyAgentToDraft(accessToken, selectedAgent.id, fullName);

      toast.success('New read-only version created successfully');

      // Close the dialog
      setLastEditorModalOpen(false);

      // Need to fetch because we created a new version
      if (response) {
        await proceedWithEdit({ agent: response, isEdit: true });
      }
    } catch (error) {
      console.error('Failed to create new version:', error);
      setAgentStateTransitionMessage('');
      toast.error('Failed to create new version');
    }
  };

  const handleDuplicate = async ({
    agentId,
    fullName,
    agentType,
    name,
  }: {
    agentId: string;
    fullName: string;
    agentType: AgentType;
    name: string;
  }) => {
    if (!accessToken || !agentId || !agentType) return;

    setIsDuplicating(true);
    setIsDemoVisible(true);

    // Show transition message
    setAgentStateTransitionMessage(
      `Duplicating and creating a new ${agentType.toLowerCase()} agent...`,
    );

    try {
      // Call duplicate agent mutation
      const newAgent = await duplicateAgent.mutateAsync({
        agentId,
        fullName,
        agentType,
        name,
      });

      // Store the version ID in localStorage
      storeRecentlyViewedAgent(newAgent.agent_template.id, newAgent.id);

      // Update the agent state
      setSelectedAgent(newAgent);
      setInitialAgentState(newAgent);

      // Navigate to the new agent
      router.push(
        APP_ROUTES.AGENTS.DETAIL.TAB(activeFile.folder + '_' + activeFile.file, newAgent.id),
      );
    } catch (error) {
      console.error('Failed to duplicate agent:', error);
    } finally {
      setIsDuplicating(false);
      setTimeout(() => {
        setAgentStateTransitionMessage('');
      }, 2000);
    }
  };

  // Function to confirm edit of historical version
  const confirmHistoricalEdit = async () => {
    if (!accessToken || !selectedAgent?.id) return;

    try {
      // Show transition loader
      setAgentStateTransitionMessage('Creating new draft version...');

      setIsDemoVisible(true);

      // Create new version from historical one
      const response = await copyAgentToDraft(accessToken, selectedAgent.id, fullName);

      // Store the version ID in localStorage
      storeRecentlyViewedAgent(response.agent_template.id, response.id);

      // Update the agent state
      setSelectedAgent(response);
      setInitialAgentState(response);

      // Close the confirmation modal
      setEditConfirmModalOpen(false);

      // Navigate to the new draft
      router.push(
        APP_ROUTES.AGENTS.DETAIL.TAB(activeFile.folder + '_' + activeFile.file, response.id),
      );

      // Hide loader after navigation with a delay to ensure the page has loaded
      toast.success('New draft created successfully');
    } catch (error) {
      console.error('Failed to create new version:', error);
      // Make sure we clear the message if there was an error
      setAgentStateTransitionMessage('');
      toast.error('Failed to create new version');
    } finally {
      setTimeout(() => {
        setAgentStateTransitionMessage('');
      }, 2000); // Give it 2 seconds after navigation
    }
  };

  // Navigates to the current draft version and opens it in edit mode
  const handleEditCurrentDraft = async () => {
    // Close the confirmation modal
    setEditConfirmModalOpen(false);
    setOverwriteDraftModalOpen(false);

    // Proceed directly to the draft version referenced by the current agent template
    await proceedWithEdit({ agent: undefined, isEdit: true });
  };

  // Function to handle overwriting the draft with live agent content
  const handleOverwriteDraft = async () => {
    if (!accessToken || !selectedAgent?.id) return;

    try {
      setAgentStateTransitionMessage('Resetting draft agent to current live agent...');
      setOverwriteDraftModalOpen(false);

      // Create new draft from live agent
      const response = await copyAgentToDraft(accessToken, selectedAgent.id, fullName);

      // Only proceed if we successfully created a draft
      if (response) {
        await proceedWithEdit({ agent: response, isEdit: true });
        toast.success('New draft created from live agent');
      } else {
        setAgentStateTransitionMessage('');
        toast.error('Failed to create new draft');
      }
    } catch (error) {
      console.error('Failed to create new draft:', error);
      setAgentStateTransitionMessage('');
      toast.error('Failed to create new draft');
    }
  };

  async function fetchAgent(newAgentId: string | null) {
    if (!accessToken || !agentId) {
      return;
    }

    try {
      let agentV2 = await getAgent(
        accessToken,
        newAgentId ? newAgentId : agentId,
        isDevMode,
        deriveFetchChannel(selectedAgent, channel),
      );

      try {
        if (agentV2) {
          // Check if the agent is the same as the one in localStorage
          const recentlyViewedAgentID = getStoredRecentlyViewedAgent(agentV2.agent_template.id);

          if (recentlyViewedAgentID && !newAgentId) {
            agentV2 = await getAgent(
              accessToken,
              recentlyViewedAgentID,
              isDevMode,
              deriveFetchChannel(selectedAgent, channel),
            );
          }
        }
      } catch (error) {
        console.error('Error checking recently viewed agent', error);
      }

      // Determine if this is a historical version (not draft or latest)
      if (
        agentV2?.id !== agentV2?.agent_template?.draft_agent_id &&
        agentV2?.id !== agentV2?.agent_template?.latest_version
      ) {
        setIsHistoricalVersion(true);
      } else {
        setIsHistoricalVersion(false);
      }

      if (
        selectedAgent?.policies?.system_prompt_status === SystemPromptStatus.PROCESSING ||
        selectedAgent?.policies?.contradiction_status === ContradictionStatus.PROCESSING
      ) {
        // Only merge processing statuses if the fetched agent matches the selected agent
        if (agentV2 && selectedAgent && agentV2.id === selectedAgent.id) {
          const newSystemPromptStatus = agentV2.policies?.system_prompt_status;
          const newContradictionStatus = agentV2.policies?.contradiction_status;
          const updatedContradictions = agentV2.policies?.contradictions;

          setSelectedAgent((prevState) => {
            if (!prevState) return prevState;

            return {
              ...prevState,
              policies: {
                ...prevState.policies,
                // Use the system_prompt_status from the backend, not the current frontend state
                system_prompt_status: newSystemPromptStatus,
                contradictions: updatedContradictions,
                contradiction_status: newContradictionStatus,
              },
              system_prompt: agentV2.system_prompt,
              system_prompt_config: agentV2.system_prompt_config,
              last_prompt_build_log_id: agentV2.last_prompt_build_log_id,
            } as Agent;
          });

          setInitialAgentState((prevState) => {
            if (!prevState) return prevState;

            return {
              ...prevState,
              policies: {
                ...prevState.policies,
                // Use the system_prompt_status from the backend, not the current frontend state
                system_prompt_status: newSystemPromptStatus,
                contradictions: updatedContradictions,
                contradiction_status: newContradictionStatus,
              },
              system_prompt: agentV2.system_prompt,
              system_prompt_config: agentV2.system_prompt_config,
              last_prompt_build_log_id: agentV2.last_prompt_build_log_id,
            } as Agent;
          });
        }
      } else {
        setSelectedAgent(agentV2 as any);
        setInitialAgentState(agentV2);
      }
      // TODO: Set welcome messages
    } catch (error) {
      toast.error('Failed to load agent');
    } finally {
      setIsLoading(false);
      setTimeout(() => {
        setAgentStateTransitionMessage('');
      }, 2000); // Give it 2 seconds after navigation
    }
  }

  useEffect(() => {
    let intervalId: NodeJS.Timeout | undefined;

    if (
      selectedAgent?.policies?.system_prompt_status === SystemPromptStatus.PROCESSING ||
      selectedAgent?.policies?.contradiction_status === ContradictionStatus.PROCESSING
    ) {
      // Poll the canonical draft agent
      intervalId = setInterval(() => {
        const targetId = selectedAgent?.agent_template?.draft_agent_id;
        if (targetId) {
          fetchAgent(targetId);
        }
      }, 10000);
    }

    // Clean up interval when component unmounts or status changes
    return () => {
      if (intervalId) {
        clearInterval(intervalId);
      }
    };
  }, [
    selectedAgent?.id,
    selectedAgent?.agent_template?.draft_agent_id,
    selectedAgent?.policies?.system_prompt_status,
    selectedAgent?.policies?.contradiction_status,
    accessToken,
    channel,
    isDevMode,
  ]);

  // Update the effect to check for changes and dispatch events
  useEffect(() => {
    if (!selectedAgent || !initialAgentState || isLoading || isChannelSwitching) return;

    // Compare current state with initial state
    const differences = deepDiff.diff(selectedAgent, initialAgentState);
    if (differences) {
      // Filter out non-significant differences
      const significantDifferences = differences.filter((diff: Diff<any, any>) => {
        // Add null checks for diff.path
        if (!diff.path) return true;

        // Case 1: Filter out empty content array to empty string conversions
        // This ignores changes where an empty array [] is converted to an empty string ""
        // These are equivalent in terms of displayed content and happen during editor normalization
        if (
          diff.kind === 'E' &&
          diff.path.includes('content') &&
          Array.isArray(diff.lhs) &&
          diff.lhs.length === 0 &&
          typeof diff.rhs === 'string' &&
          diff.rhs === ''
        ) {
          return false;
        }

        // Case 2: Filter out deletions of empty children arrays
        // This ignores when empty children arrays are removed from the document structure
        // Empty children arrays don't affect rendering and are often cleanup operations by the editor
        if (
          diff.kind === 'D' &&
          diff.path.includes('children') &&
          Array.isArray(diff.lhs) &&
          diff.lhs.length === 0
        ) {
          return false;
        }

        // Case 3: Filter out deletions of styling properties with default values
        // This ignores when default styling values are removed from the document
        // Since these are default values, removing them doesn't change the appearance
        // e.g., removing textColor="default" or textAlignment="left" doesn't change rendering
        if (
          diff.kind === 'D' &&
          ((diff.path.includes('textColor') &&
            typeof diff.lhs === 'string' &&
            diff.lhs === 'default') ||
            (diff.path.includes('backgroundColor') &&
              typeof diff.lhs === 'string' &&
              diff.lhs === 'default') ||
            (diff.path.includes('textAlignment') &&
              typeof diff.lhs === 'string' &&
              diff.lhs === 'left'))
        ) {
          return false;
        }

        // Case 4: Filter out ID deletions (which are part of block deletions)
        // IDs are internal implementation details and changes to them don't affect content
        // When blocks are restructured, IDs often change but content remains the same
        if (diff.kind === 'D' && diff.path.includes('id')) {
          return false;
        }

        // Also ignore direct ID property changes at the end of a path
        // This catches both deletions and edits to ID properties
        // For example, if I remove a row and add it back it shouldn't be
        // considered a change
        if ((diff.kind === 'D' || diff.kind === 'E') && diff.path[diff.path.length - 1] === 'id') {
          return false;
        }

        // Case 5: Filter out array changes that remove empty paragraph blocks
        // This ignores when empty paragraph blocks are removed from the document
        // Empty paragraphs don't contain visible content, so removing them
        // doesn't change what the user sees in the editor
        if (
          diff.kind === 'A' &&
          diff.item &&
          diff.item.kind === 'D' &&
          diff.item.lhs &&
          typeof diff.item.lhs === 'object' &&
          'type' in diff.item.lhs &&
          diff.item.lhs.type === 'paragraph' &&
          'content' in diff.item.lhs &&
          Array.isArray(diff.item.lhs.content) &&
          diff.item.lhs.content.length === 0
        ) {
          return false;
        }

        return true; // Keep all other differences
      });

      // Only set unsaved changes if we have meaningful differences
      const hasChanges = significantDifferences.length > 0;

      // Check if the changes are only related to approval_info or common API fields
      const onlyApprovalChanges = significantDifferences.every((diff: Diff<any, any>) => {
        if (!diff.path) return true;

        // Allow these fields to be updated without triggering auto-save
        const allowedFields = [
          'approval_info',
          'updated_at',
          'experiment',
          'user_logs',
          'last_modified_at',
          'created_at',
        ];

        return allowedFields.includes(diff.path[0]);
      });

      if (hasChanges && !onlyApprovalChanges) {
        triggerAutoSave();
      }
    }
  }, [selectedAgent, initialAgentState, isLoading]);

  const handleHistory = () => {
    setIsDemoVisible((prevState) => !prevState);
  };

  // Add this effect to handle the version history dialog opening from the sidebar
  useEffect(() => {
    const handleOpenVersionHistory = () => {
      setVersionHistoryOpen(true);
    };

    document.addEventListener('openVersionHistory', handleOpenVersionHistory);
    return () => {
      document.removeEventListener('openVersionHistory', handleOpenVersionHistory);
    };
  }, []);

  // Add effect to handle agent refresh requests from Atlas
  useEffect(() => {
    const handleRefreshAgentPolicies = async (updatedAgent: Agent): Promise<Agent> => {
      // Backend now creates blocks for all diffs (both partial and full rewrites)
      // No client-side processing needed
      return updatedAgent;
    };

    const handleRefreshAgentCode = async (updatedAgent: Agent): Promise<Agent> => updatedAgent;

    // Auto-process pending policy diffs on mount/load
    // Renders Atlas edits from outside Agent Canvas without manual refresh
    const processPendingDiffs = async () => {
      if (!selectedAgent?.id || !accessToken) return;

      const diffs = selectedAgent?.policies?.diffs;
      if (!Array.isArray(diffs) || diffs.length === 0) return;

      // Only process if there is actionable info (new_markdown or new_block_ids)
      const hasActionable = diffs.some(
        (d) =>
          (d?.new_markdown && d.new_markdown.length > 0) ||
          (Array.isArray(d?.new_block_ids) && d.new_block_ids.length > 0),
      );
      if (!hasActionable) return;

      try {
        // Re-fetch latest agent to ensure we operate on freshest data
        const latest = await getAgent(
          accessToken,
          selectedAgent.id,
          isDevMode,
          deriveFetchChannel(selectedAgent, channel),
        );
        if (!latest) return;

        const refreshedAgent = await handleRefreshAgentPolicies(latest);

        // Update state with processed policy changes
        setSelectedAgent((prev) => (prev && prev.id === latest.id ? refreshedAgent : prev));
        setInitialAgentState((prev) => (prev && prev.id === latest.id ? refreshedAgent : prev));
      } catch (e) {
        // Silently fail - diffs will be processed on next manual refresh
      }
    };

    processPendingDiffs();

    const handleRefreshAgent = async (event: Event) => {
      if (!selectedAgent?.id || !accessToken) {
        return;
      }

      const customEvent = event as CustomEvent;
      const targetAgentId: string | undefined = customEvent.detail?.agentId ?? selectedAgent.id;
      if (!targetAgentId) {
        return;
      }

      try {
        const updatedAgent = await getAgent(
          accessToken,
          targetAgentId,
          isDevMode,
          deriveFetchChannel(selectedAgent, channel),
        );

        if (updatedAgent) {
          const refreshedAgent = customEvent.detail?.hasPolicyChanges
            ? await handleRefreshAgentPolicies(updatedAgent)
            : await handleRefreshAgentCode(updatedAgent);

          setSelectedAgent((prevAgent) =>
            !prevAgent || prevAgent.id !== targetAgentId ? prevAgent : refreshedAgent,
          );

          setInitialAgentState((prevAgent) =>
            !prevAgent || prevAgent.id !== targetAgentId ? prevAgent : refreshedAgent,
          );
        }
      } catch (error) {
        // Silently fail - user can manually refresh if needed
      }
    };

    document.addEventListener('refreshAgent', handleRefreshAgent);

    return () => {
      document.removeEventListener('refreshAgent', handleRefreshAgent);
    };
  }, [selectedAgent?.id, accessToken, isDevMode, channel]);

  if (isLoading) {
    return (
      <div className="flex items-center justify-center h-full">
        <Loading />
      </div>
    );
  }

  if (!selectedAgent) {
    return (
      <div className="flex items-center justify-center h-full">
        <p>No agent found</p>
      </div>
    );
  }

  if (agentStateTransitionMessage) {
    return <LoadingOverlay message={agentStateTransitionMessage} />;
  }

  return (
    <>
      {/* Edit Confirmation Dialog for Historical Versions */}
      <Dialog open={editConfirmModalOpen} onOpenChange={setEditConfirmModalOpen}>
        <DialogContent className="sm:max-w-[500px]">
          <DialogHeader>
            <DialogTitle className="text-xl font-bold">Create new version</DialogTitle>
          </DialogHeader>
          <DialogDescription className="py-4">
            Warning: Editing this version will overwrite any changes in your current draft agent.
          </DialogDescription>
          <DialogFooter>
            <Button
              variant="outline"
              onClick={() => setEditConfirmModalOpen(false)}
              className="border-neutral-700"
            >
              Cancel
            </Button>
            <TooltipProvider>
              <Tooltip>
                <TooltipTrigger asChild>
                  <Button onClick={handleEditCurrentDraft} variant="default">
                    Edit current draft
                  </Button>
                </TooltipTrigger>
                <TooltipContent>
                  Continue editing your existing draft agent without losing any current changes
                </TooltipContent>
              </Tooltip>
            </TooltipProvider>
            <TooltipProvider>
              <Tooltip>
                <TooltipTrigger asChild>
                  <Button
                    onClick={confirmHistoricalEdit}
                    className="bg-red-600 hover:bg-red-700 text-white"
                  >
                    Overwrite draft agent
                  </Button>
                </TooltipTrigger>
                <TooltipContent>
                  Create a new draft based on this historical version, replacing your current draft
                  entirely
                </TooltipContent>
              </Tooltip>
            </TooltipProvider>
          </DialogFooter>
        </DialogContent>
      </Dialog>

      {/* Overwrite Draft Dialog for Live Agents */}
      <Dialog open={overwriteDraftModalOpen} onOpenChange={setOverwriteDraftModalOpen}>
        <DialogContent className="sm:max-w-[500px]">
          <DialogHeader>
            <DialogTitle className="text-xl font-bold">Edit agent</DialogTitle>
          </DialogHeader>
          <DialogDescription className="py-4">
            Continue editing the current draft or overwrite it with the live agent?
          </DialogDescription>
          <DialogFooter>
            <Button
              variant="outline"
              onClick={() => setOverwriteDraftModalOpen(false)}
              className="border-neutral-700"
            >
              Cancel
            </Button>
            <TooltipProvider>
              <Tooltip>
                <TooltipTrigger asChild>
                  <Button onClick={handleEditCurrentDraft} variant="default">
                    Edit current draft
                  </Button>
                </TooltipTrigger>
                <TooltipContent>
                  Continue working on your existing draft agent with all current changes preserved
                </TooltipContent>
              </Tooltip>
            </TooltipProvider>
            <TooltipProvider>
              <Tooltip>
                <TooltipTrigger asChild>
                  <Button
                    onClick={handleOverwriteDraft}
                    className="bg-red-600 hover:bg-red-700 text-white"
                  >
                    Overwrite draft
                  </Button>
                </TooltipTrigger>
                <TooltipContent>
                  Replace your current draft with a copy of the live agent, discarding all draft
                  changes
                </TooltipContent>
              </Tooltip>
            </TooltipProvider>
          </DialogFooter>
        </DialogContent>
      </Dialog>

      {/* Different Editor Warning Dialog */}
      <DifferentEditorWarningDialog
        isOpen={lastEditorModalOpen}
        onClose={() => setLastEditorModalOpen(false)}
        onCancel={handleCancelEdit}
        onContinue={(isEdit: boolean, isSave: boolean) => {
          setLastEditorModalOpen(false);
          proceedWithEdit({ agent: undefined, isEdit: isEdit, isSave: isSave });
        }}
        selectedAgent={selectedAgent}
      />

      <div className="flex w-full h-svh bg-background">
        <div className="w-full min-w-0 flex flex-col">
          <div>
            <Card className="border-none flex flex-col min-h-screen rounded-none bg-background overflow-hidden">
              <div>
                <AgentHeader
                  selected_agent={selectedAgent}
                  isStaging={isStaging}
                  isDemoVisible={isDemoVisible}
                  isAutoSaving={isAutoSaving}
                  isAwaitingSave={isAwaitingSave}
                  isDuplicating={isDuplicating}
                  onDuplicate={(agentId, agentType, name) =>
                    handleDuplicate({
                      agentId: agentId,
                      fullName: fullName,
                      agentType: agentType,
                      name: name,
                    })
                  }
                  onSaveBeforeEdit={handleSaveBeforeEdit}
                  onStage={handleStage}
                  onEdit={handleEdit}
                  onHistory={handleHistory}
                  setInitialAgentState={setInitialAgentState}
                  hasSaveError={hasSaveError}
                />
              </div>

              <div className="configuration-container px-4 py-2 flex flex-col items-start w-full max-h-[calc(100vh-60px)] min-w-[800px] overflow-auto">
                {renderComponentFromFileList(
                  activeFile,
                  availableActions,
                  selectedAgent,
                  isHistoricalVersion,
                )}
              </div>
            </Card>
          </div>
        </div>
      </div>
    </>
  );
};

const renderComponentFromFileList = (
  activeFile: { folder: string; file: string; section: string },
  availableActions?: string[],
  selectedAgent?: Agent | null,
  isHistoricalVersion?: boolean,
) => {
  // Special case for policy questions
  if (activeFile.folder === '' && activeFile.file === 'policy_questions') {
    return <PolicyQuestions />;
  }

  // Check if the folder path contains a nested structure (has a slash)
  const folderParts = activeFile.folder.split('/');
  const topLevelFolder = folderParts[0];

  // Special case for scenarios
  if (topLevelFolder === 'policies' && folderParts.length > 1 && folderParts[1] === 'scenarios') {
    return <ScenarioEditor />;
  } else if (
    topLevelFolder === 'policies' &&
    folderParts.length > 1 &&
    folderParts[1] === 'supporting_docs'
  ) {
    return <SupportingDocsEditor />;
  }

  // Find the top-level folder in agentDefaultFileList (case-insensitive)
  const folder = agentDefaultFileList.find(
    (f) => f.name.toLowerCase() === topLevelFolder.toLowerCase(),
  );

  if (!folder) {
    return <GeneralSettings />;
  }

  // If we have a nested path, traverse the folder structure
  if (folderParts.length > 1) {
    let currentFolder: any = folder;

    // Navigate through the nested folders
    for (let i = 1; i < folderParts.length; i++) {
      if (!currentFolder.folders) {
        return <GeneralSettings />;
      }

      currentFolder = currentFolder.folders.find(
        (f: any) => f.name.toLowerCase() === folderParts[i].toLowerCase(),
      );

      if (!currentFolder) {
        return <GeneralSettings />;
      }
    }

    // Now we're at the correct nested folder, find the file
    const file = currentFolder.files.find(
      (f: any) => f.name.toLowerCase() === activeFile.file.toLowerCase(),
    );

    if (!file) {
      return <GeneralSettings />;
    }

    // We already handled scenarios at the top, so this should be for other nested folders
    return <div>Invalid component type</div>;
  }

  // Handle top-level files (existing logic)
  const file = folder?.files?.find((f) => f.name.toLowerCase() === activeFile.file.toLowerCase());

  if (!file) {
    return <GeneralSettings />;
  }

  // Special case for system_prompt to avoid hooks error

  if (folder.name === '' && file.name === 'policy_questions') {
    return <PolicyQuestions />;
  } else if (['policies', 'supporting_docs'].includes(folder.name)) {
    return (
      <PolicyMarkdownFiles
        showAll={false}
        policyName={file.name}
        availableActions={availableActions}
      />
    );
  } else if (folder.name === 'data_sources') {
    if (file.name === 'knowledge_base') {
      return <KnowledgeOverview />;
    } else if (file.name === 'apis_overview') {
      return <ActionsOverview />;
    }
  } else if (folder.name === 'personalization') {
    if (file.name === 'personality') {
      return <GeneralSettings />;
    } else if (file.name === 'identities') {
      return <IdentityConfigEditor />;
    } else if (file.name === 'phone') {
      return <PhoneConfig />;
    } else if (file.name === 'conversation') {
      return <ConversationConfig />;
    } else if (file.name === 'session_analysis_config') {
      return <SessionAnalysisConfiguration />;
    }
  } else if (folder.name === 'evaluation') {
    if (file.name === 'agent_changes') {
      return <Diffs />;
    } else if (file.name === 'test_results') {
      return <LitmusTestResults />;
    } else if (file.name === 'test_suite_runs') {
      return <TestSuiteRuns />;
    } else if (file.name === 'test_cases') {
      return <LitmusTestCases />;
    } else if (file.name === 'experiments') {
      return <Experiments />;
    } else if (file.name === 'changelog') {
      return <ChangelogTimeline />;
    }
  } else if (folder.name === 'advanced') {
    if (file.name === 'global_variables') {
      return <GlobalVariables />;
    } else if (file.name === 'initialization_code') {
      return <InitializationCode />;
    } else if (file.name === 'post_conversation_code') {
      return <PostConversationCode />;
    } else if (file.name === 'code_blocks') {
      return <CodeBlockEditor />;
    }
  } else if (folder.name === 'reasoning') {
    if (file.name === 'configuration') {
      return <Reasoning />;
    }
  } else if (folder.name === 'dev_mode') {
    if (file.name === 'system_prompt') {
      return <SystemPrompt />;
    } else if (file.name === 'guardrails') {
      return <Guardrails />;
    } else if (file.name === 'processing_code') {
      return <ProcessingCode />;
    } else if (file.name === 'mcp') {
      return <MCPConfigPanel />;
    } else if (file.name === 'recording_config') {
      return <RecordingConfiguration />;
    } else if (file.name === 'repeat_session_config') {
      return <RepeatSessionConfiguration />;
    }
  }

  return <div>Invalid component type</div>;
};

interface PolicyMarkdownFilesProps {
  showAll?: boolean;
  policyName?: string;
  subheader?: string;
  availableActions?: string[];
}

const PolicyMarkdownFiles = ({
  showAll,
  policyName,
  subheader,
  availableActions,
}: PolicyMarkdownFilesProps) => {
  // We don't need these states or effects anymore since we're just rendering one policy
  if (!policyName) {
    return <div className="p-4">No policy selected</div>;
  }

  // Always render a single policy file
  return (
    <SinglePolicyFile
      key={policyName}
      policyName={policyName}
      subheader={subheader}
      availableActions={availableActions}
    />
  );
};

// Component to show a single policy file from the default files
const SinglePolicyFile = ({
  policyName,
  availableActions,
}: {
  policyName?: string;
  subheader?: string;
  availableActions?: string[];
}) => {
  const [selectedAgent, setSelectedAgent] = useAtom(selectedAgentAtom);
  const { userClass } = useAuthInfo();
  const isDevMode = useAtomValue(isDevModeAtom);
  const [isHistoricalVersion, setIsHistoricalVersion] = useState(false);
  const [localContent, setLocalContent] = useState<AppPartialBlock[]>([]);
  const lastPolicyRef = useRef<string | undefined>(undefined);

  // Check if this is a historical version by comparing IDs
  useEffect(() => {
    if (!selectedAgent?.id || !selectedAgent?.agent_template) return;

    const isHistorical =
      selectedAgent.id !== selectedAgent.agent_template.draft_agent_id &&
      selectedAgent.id !== selectedAgent.agent_template.latest_version;

    setIsHistoricalVersion(isHistorical);
  }, [selectedAgent]);

  // Sync localContent when switching files OR when policy content changes (from Atlas edits)
  useEffect(() => {
    if (!selectedAgent || !policyName) return;

    let policyBlocks: AppPartialBlock[] | undefined;

    if (policyName === AgentDetailFiles.BRAND && selectedAgent.policies?.brand) {
      policyBlocks = selectedAgent.policies.brand.blocks;
    } else if (policyName === AgentDetailFiles.RULES && selectedAgent.policies?.rules) {
      policyBlocks = selectedAgent.policies.rules.blocks;
    } else if (
      policyName === AgentDetailFiles.OVERRIDES &&
      selectedAgent.policies?.overrides &&
      isDevMode
    ) {
      policyBlocks = selectedAgent.policies.overrides.blocks;
    }

    if (policyBlocks) {
      // Update local content when policy blocks change (from refresh) or when switching files
      setLocalContent(policyBlocks);
      lastPolicyRef.current = policyName;
    }
  }, [selectedAgent?.policies, policyName, isDevMode, selectedAgent?.id]);

  // Handle content changes from user edits
  const handleUserContentChange = useCallback(
    (newBlocks: AppPartialBlock[]) => {
      if (!policyName || !newBlocks) return;

      // Update local content immediately (prevents cursor jump)
      setLocalContent(newBlocks);

      setSelectedAgent((prev) => {
        if (!prev) return prev;

        // Create a deep copy of the agent
        const updatedAgent = JSON.parse(JSON.stringify(prev));

        // Update the appropriate policy
        if (policyName === AgentDetailFiles.BRAND && updatedAgent.policies?.brand) {
          updatedAgent.policies.brand.blocks = newBlocks;
        } else if (policyName === AgentDetailFiles.RULES && updatedAgent.policies?.rules) {
          updatedAgent.policies.rules.blocks = newBlocks;

          // If we're accepting/rejecting changes, update the diff status
          if (prev?.policies?.system_prompt_status === SystemPromptStatus.PENDING_MARKDOWN_DIFFS) {
            // Check if any blocks still have diff changes
            const hasDiffChanges = newBlocks.some(
              (block: any) => block.props && block.props['data-has-diff-changes'] === 'true',
            );

            if (!hasDiffChanges && updatedAgent.policies) {
              // Create a completely new policies object to ensure state updates
              updatedAgent.policies = {
                ...updatedAgent.policies,
                rules: {
                  ...updatedAgent.policies.rules,
                  has_diff_changes: false,
                  blocks: newBlocks,
                },
                contradiction_status: ContradictionStatus.NONE,
                contradictions: {
                  ...(updatedAgent.policies.contradictions ?? {}),
                  contradictions: [],
                },
                system_prompt_status: SystemPromptStatus.NONE,
              };

              return updatedAgent;
            }
          }
        } else if (
          policyName === AgentDetailFiles.OVERRIDES &&
          updatedAgent.policies?.overrides &&
          isDevMode
        ) {
          updatedAgent.policies.overrides.blocks = newBlocks;
        }

        return updatedAgent;
      });
    },
    [policyName, setSelectedAgent, isDevMode],
  );

  const mentionsList = getVariableStoreKeys(selectedAgent);

  // For non-messaging policies, render the standard Markdown editor
  return (
    <div className="w-full h-full flex flex-col">
      <div className="h-full rounded-lg border overflow-auto">
        <MarkdownEditor
          key={policyName}
          value={localContent}
          onChange={handleUserContentChange}
          minHeight="calc(100vh - 76px)"
          headerHeight={220}
          mentionsList={mentionsList}
          availableActions={availableActions}
          disabled={
            !selectedAgent?.is_draft ||
            selectedAgent?.policies?.system_prompt_status === SystemPromptStatus.PROCESSING ||
            Boolean(
              !!selectedAgent.user_logs?.last_locked_by_id &&
              selectedAgent?.user_logs?.last_locked_by_id !== userClass?.userId &&
              selectedAgent?.agent_template?.live_agent_id,
            ) ||
            Boolean(
              selectedAgent?.policies?.diffs?.some(
                (diff) => diff.folder === 'policies' && diff.file === policyName,
              ) ?? false,
            ) ||
            selectedAgent?.approval_info?.status !== AgentApprovalStatus.NONE
          }
        />
      </div>
    </div>
  );
};

export default withProtectedRoute(AgentTabController, AuthRole.MEMBER);
