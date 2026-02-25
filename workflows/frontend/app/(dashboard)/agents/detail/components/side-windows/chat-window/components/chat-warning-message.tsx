import { SystemPromptStatus } from '@/app/(dashboard)/agents/types';
import { selectedAgentAtom } from '@/jotai/agents';
import { useAtomValue } from 'jotai';

export const ChatWarningMessage = () => {
  const selectedAgent = useAtomValue(selectedAgentAtom);

  // Only proceed if agent is in draft mode
  if (!selectedAgent?.is_draft) {
    return null;
  }

  // Determine which warning message to show based on conditions
  let warningMessage = null;

  if (
    selectedAgent?.policies?.has_policy_changes ||
    selectedAgent?.policies?.system_prompt_status === SystemPromptStatus.ERROR
  ) {
    warningMessage = 'Rebuild this agent to chat with the latest version...';
  } else if ((selectedAgent?.policies?.contradictions?.contradictions?.length ?? 0) > 0) {
    warningMessage = 'Resolve contradictions to increase agent reliability...';
  } else if (selectedAgent?.policies?.system_prompt_status === SystemPromptStatus.PROCESSING) {
    warningMessage = 'We are currently rebuilding this agent...';
  }

  // Return warning banner if there's a message to display
  return warningMessage ? (
    <div className="mt-4 flex items-center justify-center w-full py-1.5 bg-yellow-500/20">
      <span className="text-xs text-yellow-400">{warningMessage}</span>
    </div>
  ) : null;
};
