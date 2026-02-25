import { SERVER_ROUTES } from '@/app/routes';
import {
  AvailableNumbersResponse,
  CountryCodes,
  MobileNumber,
  Providers,
  WhatsAppSenderStatusResponse,
} from './types';
import { getAuthHeaders } from '@/lib/api-headers';

export const getMobileNumbers = async (
  accessToken: string,
  teamId?: string,
): Promise<MobileNumber[]> => {
  const headers = getAuthHeaders({ accessToken: accessToken });

  const qs = teamId ? `?team_id=${encodeURIComponent(teamId)}` : '';
  const response = await fetch(`${SERVER_ROUTES.MOBILE_NUMBERS.GET_ALL}${qs}`, { headers });

  if (!response.ok) {
    throw new Error('Failed to fetch mobile numbers');
  }

  const data = await response.json();
  return data;
};

export const getAvailableMobileNumbers = async (
  accessToken: string,
  countryCode: string,
  provider: Providers,
): Promise<AvailableNumbersResponse> => {
  const headers = getAuthHeaders({ accessToken: accessToken });

  const queryParams = new URLSearchParams();
  if (countryCode) queryParams.append('country_code', countryCode);
  if (provider) queryParams.append('provider', provider);
  const response = await fetch(
    `${SERVER_ROUTES.MOBILE_NUMBERS.GET_AVAILABLE}?${queryParams.toString()}`,
    {
      headers,
    },
  );

  if (!response.ok) {
    throw new Error('Failed to fetch available mobile numbers');
  }

  const data = await response.json();
  return data;
};

interface CreateMobileNumberArgsIface {
  accessToken: string;
  mobileNumber: string;
  agentTemplateId: string;
  agentName: string;
  provider: Providers;
  countryCode: CountryCodes;
  agentId?: string;
  teamId?: string;
  defaultInitializationValues?: Record<string, any>;
  description?: string;
}

export const createMobileNumber = async (
  args: CreateMobileNumberArgsIface,
): Promise<MobileNumber> => {
  const {
    accessToken,
    mobileNumber,
    agentTemplateId,
    agentName,
    provider,
    countryCode,
    agentId,
    teamId,
    defaultInitializationValues,
    description,
  } = args;
  const headers = getAuthHeaders({ accessToken: accessToken });

  const response = await fetch(SERVER_ROUTES.MOBILE_NUMBERS.CREATE, {
    method: 'POST',
    headers,
    body: JSON.stringify({
      number: mobileNumber,
      agent_template_id: agentTemplateId,
      agent_name: agentName,
      provider: provider,
      country_code: countryCode,
      ...(teamId ? { team_id: teamId } : {}),
      ...(agentId ? { agent_id: agentId } : {}),
      ...(defaultInitializationValues
        ? { default_initialization_values: defaultInitializationValues }
        : {}),
      ...(description ? { description: description } : {}),
    }),
  });

  if (!response.ok) {
    throw new Error('Failed to create mobile number');
  }

  const data = await response.json();
  return data;
};

export const deleteMobileNumber = async (
  accessToken: string,
  mobileNumberId: string,
  provider: Providers,
  teamId?: string,
): Promise<void> => {
  const headers = getAuthHeaders({ accessToken: accessToken });

  const url = teamId
    ? `${SERVER_ROUTES.MOBILE_NUMBERS.DELETE}?team_id=${encodeURIComponent(teamId)}`
    : SERVER_ROUTES.MOBILE_NUMBERS.DELETE;
  const response = await fetch(url, {
    method: 'DELETE',
    headers,
    body: JSON.stringify({ id: mobileNumberId, provider: provider }),
  });

  if (!response.ok) {
    throw new Error('Failed to delete mobile number');
  }
};

interface UpdateMobileNumberArgsIface {
  accessToken: string;
  mobileNumberId: string;
  agentTemplateId: string;
  agentName: string;
  agentId?: string;
  teamId?: string;
  defaultInitializationValues?: Record<string, any>;
  description?: string;
}

export const updateMobileNumber = async (
  args: UpdateMobileNumberArgsIface,
): Promise<MobileNumber> => {
  const {
    accessToken,
    mobileNumberId,
    agentTemplateId,
    agentName,
    agentId,
    teamId,
    defaultInitializationValues,
    description,
  } = args;
  const headers = getAuthHeaders({ accessToken: accessToken });

  console.log(
    JSON.stringify({
      id: mobileNumberId,
      agent_template_id: agentTemplateId,
      agent_name: agentName,
      ...(agentId ? { agent_id: agentId } : {}),
    }),
  );

  const response = await fetch(SERVER_ROUTES.MOBILE_NUMBERS.UPDATE, {
    method: 'POST',
    headers,
    body: JSON.stringify({
      id: mobileNumberId,
      agent_template_id: agentTemplateId,
      agent_name: agentName,
      ...(agentId ? { agent_id: agentId } : {}),
      ...(teamId ? { team_id: teamId } : {}),
      ...(defaultInitializationValues
        ? { default_initialization_values: defaultInitializationValues }
        : {}),
      ...(description !== undefined ? { description } : {}),
    }),
  });

  if (!response.ok) {
    throw new Error('Failed to update mobile number');
  }

  const data = await response.json();
  return data;
};

export const deleteDocument = async (
  accessToken: string,
  documentId: string,
  ticket_medium: string,
): Promise<boolean> => {
  const headers = getAuthHeaders({ accessToken: accessToken });

  const response = await fetch(SERVER_ROUTES.AGENTS.DELETE_DOCUMENT, {
    method: 'POST',
    headers,
    body: JSON.stringify({ doc_id: documentId, ticket_medium: ticket_medium }),
  });

  if (!response.ok) {
    return false;
  }

  return true;
};

interface CreateWhatsAppSenderArgsIface {
  accessToken: string;
  wabaId: string;
  phoneNumber: string;
  profileName: string;
  agentTemplateId?: string;
  teamId?: string;
}

export const createWhatsAppSender = async (
  args: CreateWhatsAppSenderArgsIface,
): Promise<MobileNumber> => {
  const { accessToken, wabaId, phoneNumber, profileName, agentTemplateId, teamId } = args;
  const headers = getAuthHeaders({ accessToken: accessToken });

  const body = {
    waba_id: wabaId,
    phone_number: phoneNumber,
    profile_name: profileName,
    ...(agentTemplateId ? { agent_template_id: agentTemplateId } : {}),
    ...(teamId ? { team_id: teamId } : {}),
  };

  const response = await fetch(SERVER_ROUTES.MOBILE_NUMBERS.CREATE_WHATSAPP_SENDER, {
    method: 'POST',
    headers,
    body: JSON.stringify(body),
  });

  if (!response.ok) {
    const errorText = await response.text();
    let error;
    try {
      error = JSON.parse(errorText);
    } catch {
      error = { error: errorText };
    }
    throw new Error(error.error || 'Failed to create WhatsApp sender');
  }

  return response.json();
};

export const getWhatsAppSenderStatus = async (
  accessToken: string,
  senderSid: string,
): Promise<WhatsAppSenderStatusResponse> => {
  const headers = getAuthHeaders({ accessToken: accessToken, contentType: '' });

  const url = `${SERVER_ROUTES.MOBILE_NUMBERS.GET_WHATSAPP_SENDER_STATUS}?sender_sid=${encodeURIComponent(senderSid)}`;

  const response = await fetch(url, {
    method: 'GET',
    headers,
  });

  if (!response.ok) {
    const errorText = await response.text();
    let error;
    try {
      error = JSON.parse(errorText);
    } catch {
      error = { error: errorText };
    }
    throw new Error(error.error || 'Failed to get WhatsApp sender status');
  }

  return response.json();
};
