/**
 * Agent-related helpers for BlockNote components.
 *
 * These functions are separated from specs.tsx to avoid circular dependencies.
 * specs.tsx should only contain pure BlockNote spec definitions.
 */

import { Agent, AgentDetailFolders, AgentDetailFiles } from '@/app/(dashboard)/agents/types';
import { defaultVariableStoreList } from '@/lists/agents/defualtVariableStoreList';
import {
  getDefaultActions,
  getAllActions,
} from '@/app/(dashboard)/agents/utils/getAvailableActions';

// Re-export these for convenience so components can import from one place
export { AgentDetailFolders, AgentDetailFiles };

/**
 * Get the list of variable store keys available for mentions.
 */
export const getVariableStoreKeys = (agent?: Agent | null): string[] => {
  const customerVariableStore = agent?.variable_store_schema?.properties
    ? Object.keys(agent?.variable_store_schema?.properties)
    : [];

  return [...defaultVariableStoreList, ...customerVariableStore];
};

/**
 * Get the description for a variable (for tooltip display).
 */
export const getVariableDescription = (variableName: string, agent?: Agent | null): string => {
  if (agent?.variable_store_schema?.properties?.[variableName]?.description) {
    return agent.variable_store_schema.properties[variableName].description;
  }
  return `Variable: ${variableName}`;
};

/**
 * Get the description for an action (for tooltip display).
 */
export const getActionDescription = (actionName: string, agent?: Agent | null): string => {
  const regularAction = agent?.actions?.find((a) => a.name === actionName);
  if (regularAction?.description) {
    return regularAction.description;
  }

  const codeBlock = agent?.executable_code_blocks?.find((b) => b.name === actionName);
  if (codeBlock?.description) {
    return codeBlock.description;
  }

  const defaultActions = getDefaultActions(agent);
  const defaultAction = defaultActions.find((a) => a.name === actionName);
  if (defaultAction?.description) {
    return defaultAction.description;
  }

  return `Action: ${actionName}`;
};

/**
 * Check if an action is a code block.
 */
export const isCodeBlock = (actionName: string, agent?: Agent | null): boolean => {
  return agent?.executable_code_blocks?.some((block) => block.name === actionName) ?? false;
};

/**
 * Check if an action is enabled.
 */
export const isActionEnabled = (actionName: string, agent?: Agent | null): boolean => {
  const allActions = getAllActions(agent);
  const action = allActions.find((a) => a.name === actionName);
  return action?.isEnabled ?? false;
};
