import { OpenAIMessage } from '@/app/(dashboard)/agents/types';
import { TicketMedium } from '@/app/(dashboard)/tickets/types';
import { AtlasTool, ToolResponseMap } from '@/app/constants/atlasTools';

export interface ToolResponseData<T = unknown> {
  toolName: AtlasTool;
  toolCallId: string;
  response: T;
}

export interface ToolHandlerContext {
  ticketMedium?: TicketMedium;
  messages: OpenAIMessage[];
}

export interface ToolHandlerResult {
  assistantMessage?: string;
  storeUpdates?: Record<string, any>;
}

/**
 * Handler function for Atlas tools
 * Can return void (side effects only) or ToolHandlerResult (send data back to Atlas)
 */
export type ToolHandler<K extends AtlasTool = AtlasTool> = (
  data: ToolResponseData<ToolResponseMap[K]>,
  context: ToolHandlerContext,
) => Promise<ToolHandlerResult | void> | ToolHandlerResult | void;
