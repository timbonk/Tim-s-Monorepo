import { debounce } from 'lodash-es';
import { useCallback, useEffect, useRef, useState, useMemo } from 'react';
import { Agent, Channel } from '../types';
import { useAtomValue, useSetAtom } from 'jotai';
import { selectedAgentAtom, selectedChannelAtom } from '@/jotai/agents';
import { useAuthInfo } from '@propelauth/react';
import useGetFullName from '@/hooks/auth/useGetFullName';
import { toast } from 'sonner';
import { deriveFetchChannel } from '../utils/deriveChannel';

export const useAutoSave = (
  selectedAgent: Agent,
  accessToken: string | null,
  updateAgent: (
    accessToken: string,
    fullName: string,
    selectedAgent: Agent,
    isAutoSave: boolean,
    channel?: Channel,
  ) => Promise<Agent>,
) => {
  const [isAutoSaving, setIsAutoSaving] = useState(false); // Will be true from as soon as debounce timers start
  const [isAwaitingSave, setIsAwaitingSave] = useState(false);
  const [hasPolicyChanges, setHasPolicyChanged] = useState(false);
  const [autoSaveDate, setAutoSaveDate] = useState(new Date());
  const [hasSaveError, setHasSaveError] = useState(false);
  const setSelectedAgent = useSetAtom(selectedAgentAtom);
  const channel = useAtomValue(selectedChannelAtom);
  const fullName = useGetFullName();

  // Use useRef to store the latest values and track agent changes
  const latestValues = useRef<{
    selectedAgent: Agent;
    accessToken: string | null;
    lastSavedAgentState: string | null;
    isSaving: boolean;
  }>({
    selectedAgent,
    accessToken,
    lastSavedAgentState: JSON.stringify(selectedAgent),
    isSaving: false,
  });

  // Update the ref when dependencies change
  useEffect(() => {
    latestValues.current = {
      ...latestValues.current,
      selectedAgent,
      accessToken,
    };
  }, [selectedAgent, accessToken]);

  // Determine if there are actual changes to save
  const hasUnsavedChanges = useCallback(() => {
    const currentAgentState = JSON.stringify(latestValues.current.selectedAgent);
    return currentAgentState !== latestValues.current.lastSavedAgentState;
  }, []);

  // Create the autosave function
  const autoSave = useCallback(async () => {
    setIsAwaitingSave(false);
    const { accessToken, selectedAgent, isSaving } = latestValues.current;

    // Don't save if there's already a save in progress or no changes
    if (
      !accessToken ||
      !selectedAgent ||
      // Allow autosave for canonical drafts only
      !selectedAgent.is_draft ||
      isSaving ||
      fullName === '' ||
      !hasUnsavedChanges()
    ) {
      return;
    }

    // Mark as saving
    latestValues.current.isSaving = true;
    setIsAutoSaving(true);
    setHasSaveError(false);

    try {
      const agent = await updateAgent(
        accessToken,
        fullName,
        selectedAgent,
        true,
        deriveFetchChannel(selectedAgent, channel),
      );
      const hasChanges = agent.policies?.has_policy_changes || false;

      // Update the last saved state to prevent unnecessary saves
      latestValues.current.lastSavedAgentState = JSON.stringify(selectedAgent);

      setHasPolicyChanged(hasChanges);
      setAutoSaveDate(new Date());

      // Update the selectedAgent state to reflect the new has_policy_changes value
      setSelectedAgent((prev) => {
        if (!prev) return prev;
        return {
          ...prev,
          agent_memory_status: agent.agent_memory_status,
          policies: {
            ...prev.policies,
            has_policy_changes: hasChanges,
          },
        } as Agent;
      });
    } catch (error) {
      setHasSaveError(true);
      if (error instanceof Error && error.message.includes('code=423')) {
        console.log('error', error);
        const errorMessage =
          error.message.split("string='")[1]?.split("'")[0] || 'An error occurred while saving';
        toast.error(errorMessage);
      }
      console.error(`AutoSave error:`, error);
    } finally {
      latestValues.current.isSaving = false;
      setIsAutoSaving(false);
    }
  }, [updateAgent, setSelectedAgent, hasUnsavedChanges]);

  // Create debounced function with appropriate settings
  const debouncedAutoSave = useMemo(() => debounce(autoSave, 1000, { maxWait: 3000 }), [autoSave]);

  // Clean up on unmount
  useEffect(() => {
    return () => {
      debouncedAutoSave.cancel();
    };
  }, [debouncedAutoSave]);

  // Trigger function that always accepts changes
  const triggerAutoSave = useCallback(() => {
    setIsAwaitingSave(true);
    debouncedAutoSave();
  }, [debouncedAutoSave]);

  return {
    isAutoSaving,
    hasPolicyChanges,
    autoSaveDate,
    triggerAutoSave,
    isAwaitingSave,
    hasSaveError,
  };
};
