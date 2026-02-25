import { SERVER_ROUTES } from '@/app/routes';
import {
  QATicket,
  QAAttributes,
  QATicketFilters,
  QATicketResponse,
  CreateQATicketInput,
} from './types';
import { AutoAssignPayload, AutoAssignResponse } from './types';
import { getAuthHeaders } from '@/lib/api-headers';

export const getAllQATickets = async (
  accessToken: string,
  filters: QATicketFilters = {},
): Promise<QATicketResponse> => {
  const response = await fetch(SERVER_ROUTES.QA.GET_ALL, {
    method: 'POST',
    headers: getAuthHeaders({ accessToken: accessToken }),
    body: JSON.stringify(filters),
  });

  if (!response.ok) {
    const errorData = await response.json();
    throw new Error(errorData.error || 'Failed to get QA tickets');
  }

  return await response.json();
};

interface GetQAAttributesArgsIface {
  accessToken: string;
  ticketMedium?: string;
  teamId?: string;
}

export const getQAAttributes = async (args: GetQAAttributesArgsIface): Promise<QAAttributes> => {
  const { accessToken, ticketMedium, teamId } = args;
  const body: any = {};
  if (ticketMedium) body.ticket_medium = ticketMedium;
  if (teamId) body.team_id = teamId;

  const response = await fetch(SERVER_ROUTES.QA.GET_ATTRIBUTES, {
    method: 'POST',
    headers: getAuthHeaders({ accessToken: accessToken }),
    body: JSON.stringify(body),
  });

  if (!response.ok) {
    const errorData = await response.json();
    throw new Error(errorData.error || 'Failed to get QA attributes');
  }

  return await response.json();
};

export const updateQATicket = async (
  accessToken: string,
  qaTicketData: Partial<QATicket>,
): Promise<QATicket> => {
  const response = await fetch(SERVER_ROUTES.QA.UPDATE, {
    method: 'POST',
    headers: getAuthHeaders({ accessToken: accessToken }),
    body: JSON.stringify(qaTicketData),
  });

  if (!response.ok) {
    const errorData = await response.json();
    throw new Error(errorData.error || 'Failed to update QA ticket');
  }

  return await response.json();
};

export const deleteQATicket = async (
  accessToken: string,
  qaTicketId: string,
): Promise<{ success: boolean }> => {
  const response = await fetch(SERVER_ROUTES.QA.DELETE, {
    method: 'POST',
    headers: getAuthHeaders({ accessToken: accessToken }),
    body: JSON.stringify({ id: qaTicketId }),
  });

  if (!response.ok) {
    const errorData = await response.json();
    throw new Error(errorData.error || 'Failed to delete QA ticket');
  }

  return await response.json();
};

export const createQATicket = async (
  accessToken: string,
  ticketData: CreateQATicketInput,
): Promise<QATicket> => {
  const response = await fetch(SERVER_ROUTES.QA.CREATE, {
    method: 'POST',
    headers: getAuthHeaders({ accessToken: accessToken }),
    body: JSON.stringify(ticketData),
  });

  if (!response.ok) {
    const errorData = await response.json();
    throw new Error(errorData.error || 'Failed to create QA ticket');
  }

  return await response.json();
};

// Bulk auto-assign QA tickets
export const autoAssignQATickets = async (
  accessToken: string,
  payload: AutoAssignPayload,
): Promise<AutoAssignResponse> => {
  const response = await fetch(SERVER_ROUTES.QA.AUTO_ASSIGN, {
    method: 'POST',
    headers: getAuthHeaders({ accessToken: accessToken }),
    body: JSON.stringify(payload),
  });

  if (!response.ok) {
    const errorData = await response.json();
    throw new Error(errorData.error || 'Failed to auto-assign QA tickets');
  }

  return await response.json();
};
