import {
  LLMActionTemplate,
  LLMActionTemplateAttachSummary,
  LLMActionTemplateSummary,
  LLMActionVersion,
  TestActionResponse,
} from './types';
import { SERVER_ROUTES } from '@/app/routes';
import { getAuthHeaders } from '@/lib/api-headers';

// ---------------------------------------------------------------------------
// New Template/Version API Functions
// ---------------------------------------------------------------------------

export const listTemplates = async (
  accessToken: string,
  team_id?: string | null,
): Promise<LLMActionTemplateSummary[]> => {
  const headers = getAuthHeaders({ accessToken });
  const url = team_id
    ? `${SERVER_ROUTES.ACTIONS.TEMPLATE_LIST}?team_id=${encodeURIComponent(team_id)}`
    : SERVER_ROUTES.ACTIONS.TEMPLATE_LIST;

  const response = await fetch(url, {
    method: 'GET',
    headers,
  });

  if (!response.ok) {
    throw new Error(`Failed to fetch action templates: ${response.statusText}`);
  }

  return (await response.json()) as LLMActionTemplateSummary[];
};

export const listTemplatesForAttach = async (
  accessToken: string,
  team_id?: string | null,
): Promise<LLMActionTemplateAttachSummary[]> => {
  const headers = getAuthHeaders({ accessToken });
  const url = team_id
    ? `${SERVER_ROUTES.ACTIONS.TEMPLATE_ATTACH_LIST}?team_id=${encodeURIComponent(team_id)}`
    : SERVER_ROUTES.ACTIONS.TEMPLATE_ATTACH_LIST;

  const response = await fetch(url, {
    method: 'GET',
    headers,
  });

  if (!response.ok) {
    throw new Error(`Failed to fetch action templates: ${response.statusText}`);
  }

  return (await response.json()) as LLMActionTemplateAttachSummary[];
};

export const getTemplate = async (
  accessToken: string,
  template_id: string,
): Promise<LLMActionTemplate> => {
  const headers = getAuthHeaders({ accessToken });
  const url = `${SERVER_ROUTES.ACTIONS.TEMPLATE_DETAIL}?template_id=${encodeURIComponent(template_id)}`;

  const response = await fetch(url, {
    method: 'GET',
    headers,
  });

  if (!response.ok) {
    throw new Error(`Failed to fetch action template: ${response.statusText}`);
  }

  return (await response.json()) as LLMActionTemplate;
};

export const createTemplate = async (
  accessToken: string,
  payload: {
    name: string;
    description?: string;
    method?: string;
    url?: string;
    headers?: { key: string; value: string }[];
    input_schema?: Record<string, any>;
  },
): Promise<LLMActionTemplate> => {
  const headers = getAuthHeaders({ accessToken });

  const response = await fetch(SERVER_ROUTES.ACTIONS.TEMPLATE_CREATE, {
    method: 'POST',
    headers,
    body: JSON.stringify(payload),
  });

  if (!response.ok) {
    const data = await response.json();
    const msg = typeof data.error === 'string' ? data.error : JSON.stringify(data.error);
    throw new Error(msg || 'Failed to create action template');
  }

  return (await response.json()) as LLMActionTemplate;
};

export const updateTemplate = async (
  accessToken: string,
  template_id: string,
  payload: {
    name?: string;
    description?: string;
    method?: string;
    url?: string;
    headers?: { key: string; value: string }[];
    input_schema?: Record<string, any>;
    tested_fields?: string[];
  },
): Promise<LLMActionTemplate> => {
  const headers = getAuthHeaders({ accessToken });

  const response = await fetch(SERVER_ROUTES.ACTIONS.TEMPLATE_UPDATE, {
    method: 'POST',
    headers,
    body: JSON.stringify({ template_id, ...payload }),
  });

  if (!response.ok) {
    const data = await response.json();
    const msg = typeof data.error === 'string' ? data.error : JSON.stringify(data.error);
    throw new Error(msg || 'Failed to update action template');
  }

  return (await response.json()) as LLMActionTemplate;
};

export const getTemplateVersions = async (
  accessToken: string,
  template_id: string,
): Promise<LLMActionVersion[]> => {
  const headers = getAuthHeaders({ accessToken });
  const url = `${SERVER_ROUTES.ACTIONS.TEMPLATE_VERSIONS}?template_id=${encodeURIComponent(template_id)}`;

  const response = await fetch(url, {
    method: 'GET',
    headers,
  });

  if (!response.ok) {
    throw new Error(`Failed to fetch template versions: ${response.statusText}`);
  }

  return (await response.json()) as LLMActionVersion[];
};

export const publishTemplate = async (
  accessToken: string,
  template_id: string,
): Promise<LLMActionVersion> => {
  const headers = getAuthHeaders({ accessToken });

  const response = await fetch(SERVER_ROUTES.ACTIONS.TEMPLATE_PUBLISH, {
    method: 'POST',
    headers,
    body: JSON.stringify({ template_id }),
  });

  if (!response.ok) {
    const data = await response.json();
    const msg = typeof data.error === 'string' ? data.error : JSON.stringify(data.error);
    throw new Error(msg || 'Failed to publish action');
  }

  return (await response.json()) as LLMActionVersion;
};

export const deleteTemplate = async (accessToken: string, template_id: string): Promise<void> => {
  const headers = getAuthHeaders({ accessToken });

  const response = await fetch(SERVER_ROUTES.ACTIONS.TEMPLATE_DELETE, {
    method: 'POST',
    headers,
    body: JSON.stringify({ template_id }),
  });

  if (!response.ok) {
    const data = await response.json();
    const msg = typeof data.error === 'string' ? data.error : JSON.stringify(data.error);
    throw new Error(msg || 'Failed to delete action template');
  }
};

export const testActionByTemplate = async (
  accessToken: string,
  template_id: string,
  inputValues: Record<string, any>,
): Promise<TestActionResponse> => {
  const headers = getAuthHeaders({ accessToken });

  const response = await fetch(SERVER_ROUTES.ACTIONS.TEST, {
    method: 'POST',
    headers,
    body: JSON.stringify({
      template_id,
      input_values: inputValues,
    }),
  });

  return (await response.json()) as TestActionResponse;
};
