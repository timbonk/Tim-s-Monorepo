import { Agent } from '../types';

interface DefaultAction {
  name: string;
  description: string;
  isEnabled: boolean;
}

const DEFAULT_ACTIONS: Record<string, string> = {
  send_sms: 'Send an SMS message to the user',
  get_keypad_input: "Get input from the user's keypad",
  transfer_conversation: 'Transfer the conversation to a human agent',
  end_conversation: 'End the current conversation',
};

export const getDefaultActions = (selectedAgent: Agent | null | undefined): DefaultAction[] => {
  if (!selectedAgent) return [];

  const defaultActionConfigs = [
    {
      name: 'send_sms',
      description: DEFAULT_ACTIONS.send_sms,
      isEnabled: selectedAgent.voice_config?.allow_send_sms_tool ?? false,
    },
    {
      name: 'get_keypad_input',
      description: DEFAULT_ACTIONS.get_keypad_input,
      isEnabled: selectedAgent.voice_config?.allow_keypad_input_tool ?? false,
    },
    {
      name: 'transfer_conversation',
      description: DEFAULT_ACTIONS.transfer_conversation,
      isEnabled: selectedAgent.human_transfer_config?.enabled ?? false,
    },
    {
      name: 'end_conversation',
      description: DEFAULT_ACTIONS.end_conversation,
      isEnabled: selectedAgent.close_ticket_config?.enabled ?? false,
    },
  ];

  return defaultActionConfigs;
};

export const getAvailableActions = (selectedAgent: Agent | null | undefined): string[] => {
  if (!selectedAgent) return [];

  return [
    ...(selectedAgent.actions
      ?.filter((action) => action.is_available_to_llm)
      .map((action) => action.name) ?? []),
    ...(selectedAgent.executable_code_blocks
      ?.filter((block) => block.is_active)
      .map((block) => block.name) ?? []),
    ...(getDefaultActions(selectedAgent)
      ?.filter((action) => action.isEnabled)
      .map((action) => action.name) ?? []),
  ];
};

export const getAllActions = (
  selectedAgent: Agent | null | undefined,
): { name: string; isEnabled: boolean }[] => {
  if (!selectedAgent) return [];

  const actions: { name: string; isEnabled: boolean }[] = [];

  // Add regular actions (both enabled and disabled)
  if (selectedAgent.actions) {
    actions.push(
      ...selectedAgent.actions.map((action) => ({
        name: action.name,
        isEnabled: action.is_available_to_llm,
      })),
    );
  }

  // Add code blocks (both enabled and disabled)
  if (selectedAgent.executable_code_blocks) {
    actions.push(
      ...selectedAgent.executable_code_blocks.map((block) => ({
        name: block.name,
        isEnabled: block.is_active,
      })),
    );
  }

  // Add default actions (both enabled and disabled)
  const defaultActions = getDefaultActions(selectedAgent);
  actions.push(
    ...defaultActions.map((action) => ({ name: action.name, isEnabled: action.isEnabled })),
  );

  // Sort: enabled actions first, then disabled actions
  return actions.sort((a, b) => {
    if (a.isEnabled === b.isEnabled) return 0;
    return a.isEnabled ? -1 : 1;
  });
};
