import { useMemo } from 'react';
import { useAuthInfo } from '@propelauth/react';
import { Agent } from '../types';
import { isAgentInteractionLocked } from '../utils/isAgentInteractionLocked';

/**
 * Hook to determine if an agent is locked for editing.
 * An agent is locked when the user doesn't have permission to edit it
 * (e.g., non-owner viewing a locked agent, or insufficient role permissions).
 *
 * @param agent - The agent to check, or null if no agent is selected
 * @returns true if the agent is locked and should not be editable
 */
export const useIsAgentLocked = (agent: Agent | null): boolean => {
  const { userClass } = useAuthInfo();
  return useMemo(() => isAgentInteractionLocked(agent, userClass ?? null), [agent, userClass]);
};
