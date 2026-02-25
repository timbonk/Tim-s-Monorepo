import { ToolHandler } from './toolTypes';
import { AtlasTool } from '@/app/constants/atlasTools';

const handlers = new Map<AtlasTool, ToolHandler>();

export const registerToolHandler = <K extends AtlasTool>(
  toolName: K,
  handler: ToolHandler<K>,
): void => {
  handlers.set(toolName, handler as ToolHandler);
};

/**
 * Get a registered tool handler
 * @param toolName - Name of the tool to retrieve
 * @returns Handler function if registered, undefined otherwise
 */
export const getToolHandler = (toolName: string): ToolHandler | undefined => {
  return handlers.get(toolName as AtlasTool);
};

/**
 * Check if a tool has a registered handler
 * @param toolName - Name of the tool to check
 * @returns True if handler is registered, false otherwise
 */
export const hasToolHandler = (toolName: string): boolean => {
  return handlers.has(toolName as AtlasTool);
};

/**
 * Get all registered tool names
 * @returns Array of registered tool names
 */
export const getRegisteredTools = (): AtlasTool[] => {
  return Array.from(handlers.keys());
};

/**
 * Clear all registered handlers (useful for testing)
 */
export const clearToolHandlers = (): void => {
  handlers.clear();
};
