import { ToolHandler, ToolHandlerResult } from '../toolTypes';
import { AtlasClientSideTool } from '@/app/constants/atlasTools';
import { registerToolHandler } from '../toolRegistry';
import { getDefaultStore } from 'jotai';
import { selectedAgentAtom } from '@/jotai/agents';
import { currentTeamAtom } from '@/jotai/teams';

/** Returns current page info (URL, title, referrer) for Atlas context */
export const handleGetPageContext: ToolHandler<
  typeof AtlasClientSideTool.GET_PAGE_CONTEXT
> = (): ToolHandlerResult => {
  const href = window.location?.href || '';
  const title = document?.title || '';
  const referrer = document?.referrer || '';

  // Pull current agent selection and team from global Jotai store (works outside React)
  const store = getDefaultStore();
  const selectedAgent = store.get(selectedAgentAtom);
  const currentTeam = store.get(currentTeamAtom);

  const agentId = selectedAgent?.id ?? null;
  const agentTemplateId = selectedAgent?.agent_template?.id ?? null;
  const teamId = currentTeam?.id ?? null;

  const storeUpdates: Record<string, any> = {};
  // Always provide explicit values so the server store can both set and clear context
  storeUpdates.agent_id = agentId;
  storeUpdates.agent_template_id = agentTemplateId;
  storeUpdates.team_id = teamId;

  return {
    assistantMessage: `Current page URL: ${href}\nTitle: ${title}\nReferrer: ${referrer}`,
    storeUpdates,
  };
};

registerToolHandler(AtlasClientSideTool.GET_PAGE_CONTEXT, handleGetPageContext);
