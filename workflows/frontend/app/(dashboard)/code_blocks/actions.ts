import {
  SharedCodeKind,
  PublishStatus,
  SharedCodeTemplate,
  SharedCodeVersion,
  PaginatedResponse,
} from './types';
import { SERVER_ROUTES } from '@/app/routes';
import { getAuthHeaders } from '@/lib/api-headers';

// List templates
export const listSharedCodeTemplates = async (
  accessToken: string,
  params: {
    page?: number;
    items_per_page?: number;
    search?: string;
    kind?: SharedCodeKind;
    include_inactive?: boolean;
    team_id?: string;
  } = {},
): Promise<PaginatedResponse<SharedCodeTemplate>> => {
  const response = await fetch(SERVER_ROUTES.AGENTS.SHARED_CODE_LIST_TEMPLATES, {
    method: 'POST',
    headers: getAuthHeaders({ accessToken: accessToken }),
    body: JSON.stringify(params),
  });

  if (!response.ok) {
    const errorData = await response.json().catch(() => ({}));
    throw new Error(errorData.error || 'Failed to list shared code templates');
  }

  return response.json();
};

// List versions
export const listSharedCodeVersions = async (
  accessToken: string,
  template_id: string,
  params: { page?: number; items_per_page?: number; status?: PublishStatus } = {},
): Promise<PaginatedResponse<SharedCodeVersion>> => {
  const response = await fetch(SERVER_ROUTES.AGENTS.SHARED_CODE_LIST_VERSIONS, {
    method: 'POST',
    headers: getAuthHeaders({ accessToken: accessToken }),
    body: JSON.stringify({ template_id, ...params }),
  });

  if (!response.ok) {
    const errorData = await response.json().catch(() => ({}));
    throw new Error(errorData.error || 'Failed to list shared code versions');
  }

  return response.json();
};

// Create template
export const createSharedCodeTemplate = async (
  accessToken: string,
  body: { name: string; kind: SharedCodeKind; description?: string; team_id?: string },
): Promise<SharedCodeTemplate> => {
  const response = await fetch(SERVER_ROUTES.AGENTS.SHARED_CODE_CREATE_TEMPLATE, {
    method: 'POST',
    headers: getAuthHeaders({ accessToken: accessToken }),
    body: JSON.stringify(body),
  });

  if (!response.ok) {
    const errorData = await response.json().catch(() => ({}));
    throw new Error(errorData.error || 'Failed to create shared code template');
  }

  return response.json();
};

// Create version
export const createSharedCodeVersion = async (
  accessToken: string,
  body: {
    template_id: string;
    code: string;
    commit_message?: string;
    input_schema?: unknown;
  },
): Promise<SharedCodeVersion> => {
  const response = await fetch(SERVER_ROUTES.AGENTS.SHARED_CODE_CREATE_VERSION, {
    method: 'POST',
    headers: getAuthHeaders({ accessToken: accessToken }),
    body: JSON.stringify(body),
  });

  if (!response.ok) {
    const errorData = await response.json().catch(() => ({}));
    throw new Error(errorData.error || 'Failed to create shared code version');
  }

  return response.json();
};

// Publish version
export const publishSharedCodeVersion = async (
  accessToken: string,
  template_id: string,
): Promise<SharedCodeVersion> => {
  const response = await fetch(SERVER_ROUTES.AGENTS.SHARED_CODE_PUBLISH_VERSION, {
    method: 'POST',
    headers: getAuthHeaders({ accessToken: accessToken }),
    body: JSON.stringify({ template_id }),
  });

  if (!response.ok) {
    const errorData = await response.json().catch(() => ({}));
    throw new Error(errorData.error || 'Failed to publish shared code version');
  }

  return response.json();
};

// Update version (draft-only)
export const updateSharedCodeVersion = async (
  accessToken: string,
  body: {
    version_id: string;
    code?: string;
    commit_message?: string;
    input_schema?: unknown;
  },
): Promise<SharedCodeVersion> => {
  const response = await fetch(SERVER_ROUTES.AGENTS.SHARED_CODE_UPDATE_VERSION, {
    method: 'POST',
    headers: getAuthHeaders({ accessToken: accessToken }),
    body: JSON.stringify(body),
  });

  if (!response.ok) {
    const errorData = await response.json().catch(() => ({}));
    throw new Error(errorData.error || 'Failed to update shared code version');
  }

  return response.json();
};

// Get template by id
export const getSharedCodeTemplate = async (
  accessToken: string,
  template_id: string,
): Promise<SharedCodeTemplate> => {
  const response = await fetch(SERVER_ROUTES.AGENTS.SHARED_CODE_GET_TEMPLATE, {
    method: 'POST',
    headers: getAuthHeaders({ accessToken: accessToken }),
    body: JSON.stringify({ template_id }),
  });

  if (!response.ok) {
    const errorData = await response.json().catch(() => ({}));
    throw new Error(errorData.error || 'Failed to load template');
  }

  return response.json();
};
