import { ToolHandler } from '../toolTypes';
import { AtlasClientSideTool } from '@/app/constants/atlasTools';
import { updateTicketsFilterWithIds } from '../utils/filterUpdater';
import { registerToolHandler } from '../toolRegistry';

/** Filters tickets table to specific conversation IDs via Atlas WebSocket */
export const handleUpdateTicketsFilter: ToolHandler<
  typeof AtlasClientSideTool.UPDATE_TICKETS_FILTER
> = (data, context) => {
  const ticketIds = data.response?.ticket_ids;

  if (!context.ticketMedium) {
    return;
  }

  if (!ticketIds || ticketIds.length === 0) {
    updateTicketsFilterWithIds([], context.ticketMedium, 'Atlas query');
    return;
  }

  updateTicketsFilterWithIds(ticketIds, context.ticketMedium, 'Atlas query');
};

registerToolHandler(AtlasClientSideTool.UPDATE_TICKETS_FILTER, handleUpdateTicketsFilter);
