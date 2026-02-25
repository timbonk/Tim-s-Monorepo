import {
  GetTicketsResponse,
  AggregationItem,
  TimeRange,
  TicketMedium,
  AddTestCaseParams,
  GetVoiceTicketHistoryResponse,
  HistoryTicket,
  ExplainReasoningParams,
  ExplainReasoningResponse,
} from './types';
import { TicketFilter } from '../dashboard/types';
import { SERVER_ROUTES } from '@/app/routes';
import { OpenAIMessage } from '../agents/types';
import { getAuthHeaders } from '@/lib/api-headers';
// SERVER_ROUTES already imported above

export const getTickets = async (
  accessToken: string,
  filter: TicketFilter,
): Promise<GetTicketsResponse> => {
  const body = {
    filter,
  };

  const response = await fetch(
    filter.ticket_medium === TicketMedium.CHAT
      ? SERVER_ROUTES.ANALYTICS.GET_CHAT_TICKETS
      : filter.ticket_medium === TicketMedium.VOICE
        ? SERVER_ROUTES.ANALYTICS.GET_VOICE_TICKETS
        : SERVER_ROUTES.ANALYTICS.GET_EMAIL_TICKETS,
    {
      method: 'POST',
      headers: getAuthHeaders({ accessToken: accessToken }),
      body: JSON.stringify(body),
    },
  );

  const data = await response.json();

  return data;
};

/**
 * Fetch a single ticket with full details (messages, agent_config, etc.)
 * Used when opening ticket sheet to get full data not included in table view
 */
export const getSingleTicketWithFullDetails = async (
  accessToken: string,
  ticketId: string,
  ticketMedium: TicketMedium,
): Promise<GetTicketsResponse> => {
  const filter = {
    ticket_medium: ticketMedium,
    conversation_ids: [ticketId],
    include_full_details: true,
    items_per_page: 1,
    page: 1,
    // Wide time range to ensure we find the ticket
    time_range: {
      start_time: 0,
      end_time: Date.now(),
    },
  };

  const body = { filter };

  const response = await fetch(
    ticketMedium === TicketMedium.CHAT
      ? SERVER_ROUTES.ANALYTICS.GET_CHAT_TICKETS
      : ticketMedium === TicketMedium.VOICE
        ? SERVER_ROUTES.ANALYTICS.GET_VOICE_TICKETS
        : SERVER_ROUTES.ANALYTICS.GET_EMAIL_TICKETS,
    {
      method: 'POST',
      headers: getAuthHeaders({ accessToken }),
      body: JSON.stringify(body),
    },
  );

  return response.json();
};

export interface TicketCountResponse {
  label: string;
  count: number;
  previous_count: number;
  rate?: number;
  previous_rate?: number;
}

interface GetTicketTypesArgsIface {
  accessToken: string;
  timeRange: TimeRange;
  ticketMedium?: TicketMedium;
  ticketTypes?: string[];
}

export const getTicketTypes = async (args: GetTicketTypesArgsIface): Promise<AggregationItem[]> => {
  const { accessToken, timeRange, ticketMedium, ticketTypes } = args;
  const body = {
    time_range: timeRange,
    ticket_medium: ticketMedium,
    ticket_types: ticketTypes,
  };

  const response = await fetch(SERVER_ROUTES.ANALYTICS.GET_TICKET_TYPES, {
    method: 'POST',
    headers: getAuthHeaders({ accessToken: accessToken }),
    body: JSON.stringify(body),
  });

  if (response.status === 200) {
    const data = await response.json();
    return data;
  }

  return [];
};

export const getVoiceRecordingPresignedURL = async (
  accessToken: string,
  recording_url: string,
  orgId: string,
): Promise<{ presigned_url: string }> => {
  const body = {
    recording_url: recording_url,
    org_id: orgId,
  };

  const response = await fetch(SERVER_ROUTES.ANALYTICS.GET_VOICE_RECORDING_PRESIGNED_URL, {
    method: 'POST',
    headers: getAuthHeaders({ accessToken: accessToken }),
    body: JSON.stringify(body),
  });

  if (response.status === 200) {
    const data = await response.json();
    return data;
  }

  return { presigned_url: '' };
};

// Fetch available ticket attribute filters (agents, statuses, reasons, signals, etc.)
export const getFilters = async (
  accessToken: string,
  ticket_medium: TicketMedium = TicketMedium.CHAT,
  teamId?: string,
) => {
  const url =
    ticket_medium === TicketMedium.CHAT
      ? SERVER_ROUTES.ANALYTICS.GET_CHAT_TICKET_ATTRIBUTES
      : ticket_medium === TicketMedium.VOICE
        ? SERVER_ROUTES.ANALYTICS.GET_VOICE_TICKET_ATTRIBUTES
        : SERVER_ROUTES.ANALYTICS.GET_EMAIL_TICKET_ATTRIBUTES;

  const response = await fetch(url, {
    method: 'POST',
    headers: getAuthHeaders({ accessToken: accessToken }),
    body: teamId ? JSON.stringify({ team_id: teamId }) : undefined,
  });

  if (!response.ok) {
    throw new Error('Failed to get ticket attribute filters');
  }
  return response.json();
};

export const addTestCase = async (
  accessToken: string,
  params: AddTestCaseParams,
): Promise<{ success: boolean; test_case_id?: string; message?: string; error?: string }> => {
  try {
    const response = await fetch(SERVER_ROUTES.AGENTS.ADD_TEST_CASE, {
      method: 'POST',
      headers: getAuthHeaders({ accessToken: accessToken }),
      body: JSON.stringify(params),
    });

    const data = await response.json();

    if (response.ok) {
      return {
        success: true,
        test_case_id: data.test_case_id,
        message: data.message,
      };
    }

    return {
      success: false,
      error: data.error || 'Failed to add test case',
    };
  } catch (error) {
    console.error('Error adding test case:', error);
    return {
      success: false,
      error: 'An error occurred while adding the test case',
    };
  }
};

export const translateText = async (
  accessToken: string,
  messages: OpenAIMessage[],
): Promise<{ messages: OpenAIMessage[] }> => {
  const response = await fetch(SERVER_ROUTES.ANALYTICS.TRANSLATE_TEXT, {
    method: 'POST',
    headers: getAuthHeaders({ accessToken: accessToken }),
    body: JSON.stringify({ messages }),
  });

  if (response.status === 200) {
    const data = await response.json();
    return data;
  }

  throw new Error('Failed to translate text');
};

export const getVoiceTicketHistory = async (
  accessToken: string,
  params: {
    from_number: string;
    anchor_created_at?: number;
    current_call_id?: string;
    limit?: number;
  },
): Promise<GetVoiceTicketHistoryResponse> => {
  const response = await fetch(SERVER_ROUTES.ANALYTICS.GET_VOICE_TICKET_HISTORY, {
    method: 'POST',
    headers: getAuthHeaders({ accessToken: accessToken }),
    body: JSON.stringify(params),
  });

  if (!response.ok) {
    throw new Error('Failed to fetch ticket history');
  }

  return response.json();
};

export const explainReasoning = async (
  accessToken: string,
  params: ExplainReasoningParams,
): Promise<ExplainReasoningResponse> => {
  const response = await fetch(SERVER_ROUTES.ANALYTICS.EXPLAIN_REASONING, {
    method: 'POST',
    headers: getAuthHeaders({ accessToken: accessToken }),
    body: JSON.stringify(params),
  });

  if (!response.ok) {
    throw new Error('Failed to get explanation');
  }

  return response.json();
};

// Ticket Sets API functions
export const listTicketSets = async (
  accessToken: string,
  ticketMedium: TicketMedium,
  teamId?: string,
): Promise<{ ticket_sets: any[] }> => {
  const response = await fetch(SERVER_ROUTES.ANALYTICS.LIST_TICKET_SETS, {
    method: 'POST',
    headers: getAuthHeaders({ accessToken: accessToken }),
    body: JSON.stringify({ ticket_medium: ticketMedium, team_id: teamId }),
  });

  if (!response.ok) {
    throw new Error('Failed to list ticket sets');
  }

  return response.json();
};

export const deleteTicketSet = async (
  accessToken: string,
  setId: string,
  teamId?: string,
): Promise<{ message: string }> => {
  const response = await fetch(SERVER_ROUTES.ANALYTICS.DELETE_TICKET_SET(setId), {
    method: 'POST',
    headers: getAuthHeaders({ accessToken: accessToken }),
    body: JSON.stringify({ team_id: teamId }),
  });

  if (!response.ok) {
    throw new Error('Failed to delete ticket set');
  }

  return response.json();
};

export const getTicketSetTickets = async (
  accessToken: string,
  setId: string,
  teamId?: string,
  page: number = 1,
  itemsPerPage: number = 50,
): Promise<GetTicketsResponse> => {
  const response = await fetch(SERVER_ROUTES.ANALYTICS.GET_TICKET_SET_TICKETS(setId), {
    method: 'POST',
    headers: getAuthHeaders({ accessToken: accessToken }),
    body: JSON.stringify({
      team_id: teamId,
      page,
      items_per_page: itemsPerPage,
    }),
  });

  if (!response.ok) {
    throw new Error('Failed to get tickets from ticket set');
  }

  const data = await response.json();

  return {
    tickets: data.tickets || [],
    additional_tickets: [],
    pagination: data.pagination,
  };
};
