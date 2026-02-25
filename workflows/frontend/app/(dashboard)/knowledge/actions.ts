'use server';

import { KNOWLEDGE_BASE_API_ROUTE } from '@/constants/apis.ts/internal-routes/routes';
import {
  DocumentUploadTask,
  KBDocument,
  KnowledgeBase,
  S3PreSignedUrl,
  DocumentFilter,
  DocumentResponse,
  DocumentVersionsResponse,
  UrlConfig,
  CreateUrlConfigsRequest,
  UpdateUrlConfigRequest,
} from './types';
import { API_PREFIX } from '@/config';
import { SERVER_ROUTES } from '@/app/routes';
import { getAuthHeaders } from '@/lib/api-headers';

export const getAllKnowledgeBases = async (
  accessToken: string,
  teamId?: string,
): Promise<KnowledgeBase[]> => {
  const headers = getAuthHeaders({ accessToken: accessToken, teamId: teamId });

  const qs = teamId ? `?team_id=${encodeURIComponent(teamId)}` : '';
  const response = await fetch(`${SERVER_ROUTES.KNOWLEDGE_BASE.GET_ALL}${qs}`, { headers });

  const data: KnowledgeBase[] = await response.json();
  return data;
};

export const updateKnowledgeBase = async (
  accessToken: string,
  kb: KnowledgeBase,
  teamId?: string,
): Promise<KnowledgeBase[]> => {
  const headers = getAuthHeaders({ accessToken: accessToken, teamId: teamId });

  const body = {
    id: kb.id,
    name: kb.name,
    description: kb.description,
    ...(teamId ? { team_id: teamId } : {}),
  };

  const response = await fetch(SERVER_ROUTES.KNOWLEDGE_BASE.UPDATE, {
    headers,
    method: 'POST',
    body: JSON.stringify(body),
  });

  const data: KnowledgeBase[] = await response.json();
  return data;
};

export const createKnowledgeBase = async (
  accessToken: string,
  kb: Partial<KnowledgeBase>,
  teamId?: string,
): Promise<KnowledgeBase> => {
  const headers = getAuthHeaders({ accessToken: accessToken, teamId: teamId });

  try {
    const response = await fetch(SERVER_ROUTES.KNOWLEDGE_BASE.CREATE, {
      headers,
      method: 'POST',
      body: JSON.stringify(kb),
    });

    const responseText = await response.text();

    if (!response.ok) {
      console.error('API Error:', {
        status: response.status,
        statusText: response.statusText,
        body: responseText,
        url: response.url,
        headers: Object.fromEntries(response.headers.entries()),
      });
      throw new Error(`API error: ${response.status} ${response.statusText}\n${responseText}`);
    }

    try {
      const data: KnowledgeBase = JSON.parse(responseText);
      return data;
    } catch (parseError) {
      console.error('Failed to parse API response:', parseError);
      throw new Error('Invalid JSON response from server');
    }
  } catch (error) {
    console.error('Error in createKnowledgeBase:', error);
    throw error;
  }
};

export const deleteKnowledgeBase = async (
  accessToken: string,
  id: string,
  teamId?: string,
): Promise<{ message: string; status: number }> => {
  const headers = getAuthHeaders({ accessToken: accessToken, teamId: teamId });

  const response = await fetch(SERVER_ROUTES.KNOWLEDGE_BASE.DELETE, {
    headers,
    method: 'POST',
    body: JSON.stringify({ id, ...(teamId ? { team_id: teamId } : {}) }),
  });

  const data: { message: string; status: number } = await response.json();
  return data;
};

export const notifyUploadComplete = async (
  accessToken: string,
  kbId: string,
  fileName: string,
): Promise<void> => {
  const headers = getAuthHeaders({ accessToken: accessToken });

  const response = await fetch(`${API_PREFIX}/${KNOWLEDGE_BASE_API_ROUTE}/notify_upload_complete`, {
    headers,
    method: 'POST',
    body: JSON.stringify({ knowledge_base_id: kbId, file_name: fileName }),
  });

  if (response.status !== 200 && response.status !== 201) {
    throw new Error('Failed to create a processing job');
  }
};

export const getUploadUrl = async (accessToken: string, kbId: string): Promise<S3PreSignedUrl> => {
  const headers = getAuthHeaders({ accessToken: accessToken });

  const response = await fetch(SERVER_ROUTES.KNOWLEDGE_BASE.GET_UPLOAD_URL, {
    headers,
    method: 'POST',
    body: JSON.stringify({ knowledge_base_id: kbId }),
  });

  const data: S3PreSignedUrl = await response.json();
  return data;
};

export const getTaskStatus = async (
  accessToken: string,
  kbId: string,
): Promise<DocumentUploadTask | null> => {
  const headers = getAuthHeaders({ accessToken: accessToken });

  const response = await fetch(SERVER_ROUTES.KNOWLEDGE_BASE.TASK_STATUS_GET, {
    headers,
    method: 'POST',
    body: JSON.stringify({ knowledge_base_id: kbId }),
  });

  if (response.status !== 200 && response.status !== 201) {
    return null;
  }

  const data: DocumentUploadTask = await response.json();
  return data;
};

export const getDocuments = async (
  accessToken: string,
  kbId: string,
  filter: DocumentFilter,
): Promise<DocumentResponse> => {
  const response = await fetch(SERVER_ROUTES.KNOWLEDGE_BASE.DOCUMENTS_GET, {
    method: 'POST',
    headers: getAuthHeaders({ accessToken: accessToken }),
    body: JSON.stringify({
      knowledge_base_id: kbId,
      filter: filter,
    }),
  });

  if (!response.ok) {
    throw new Error('Failed to fetch documents');
  }

  return response.json();
};

export const updateDocument = async (
  accessToken: string,
  kbId: string,
  document: KBDocument,
  teamId?: string,
): Promise<KBDocument> => {
  const response = await fetch(SERVER_ROUTES.KNOWLEDGE_BASE.DOCUMENTS_UPDATE, {
    method: 'POST',
    headers: getAuthHeaders({ accessToken: accessToken, teamId }),
    body: JSON.stringify({
      knowledge_base_id: kbId,
      document,
    }),
  });

  if (!response.ok) {
    throw new Error('Failed to update document');
  }

  const data: { document: KBDocument } = await response.json();
  return data.document;
};

export const getDocumentVersions = async (
  accessToken: string,
  kbId: string,
  documentId: string,
  page: number = 1,
  itemsPerPage: number = 20,
  teamId?: string,
): Promise<DocumentVersionsResponse> => {
  const response = await fetch(SERVER_ROUTES.KNOWLEDGE_BASE.DOCUMENTS_VERSIONS_GET, {
    method: 'POST',
    headers: getAuthHeaders({ accessToken: accessToken, teamId }),
    body: JSON.stringify({
      knowledge_base_id: kbId,
      document_id: documentId,
      page,
      items_per_page: itemsPerPage,
    }),
  });

  if (!response.ok) {
    throw new Error('Failed to fetch document versions');
  }

  return response.json();
};

export const deleteDocuments = async (
  accessToken: string,
  kbId: string,
  documentIds: string[],
  teamId?: string,
): Promise<void> => {
  const response = await fetch(SERVER_ROUTES.KNOWLEDGE_BASE.DOCUMENTS_DELETE, {
    method: 'POST',
    headers: getAuthHeaders({ accessToken: accessToken, teamId }),
    body: JSON.stringify({
      knowledge_base_id: kbId,
      document_ids: documentIds,
    }),
  });

  if (!response.ok) {
    throw new Error('Failed to delete documents');
  }
};

// List all URL configs for a KB
export const listUrlConfigs = async (accessToken: string, kbId: string): Promise<UrlConfig[]> => {
  const response = await fetch(
    `${SERVER_ROUTES.KNOWLEDGE_BASE.URL_CONFIGS}?knowledge_base_id=${kbId}`,
    {
      method: 'GET',
      headers: getAuthHeaders({ accessToken: accessToken }),
    },
  );

  if (!response.ok) {
    throw new Error('Failed to fetch URL configs');
  }

  return response.json();
};

// Create one or multiple URL configs
export const createUrlConfigs = async (
  accessToken: string,
  request: CreateUrlConfigsRequest,
): Promise<UrlConfig[]> => {
  const response = await fetch(SERVER_ROUTES.KNOWLEDGE_BASE.URL_CONFIGS_CREATE, {
    method: 'POST',
    headers: getAuthHeaders({ accessToken: accessToken }),
    body: JSON.stringify(request),
  });

  if (!response.ok) {
    throw new Error('Failed to create URL configs');
  }

  return response.json();
};

// Update a single URL config
export const updateUrlConfig = async (
  accessToken: string,
  urlConfigId: number,
  config: UpdateUrlConfigRequest,
): Promise<UrlConfig> => {
  const response = await fetch(`${SERVER_ROUTES.KNOWLEDGE_BASE.URL_CONFIGS}/${urlConfigId}`, {
    method: 'PATCH',
    headers: getAuthHeaders({ accessToken: accessToken }),
    body: JSON.stringify(config),
  });

  if (!response.ok) {
    throw new Error('Failed to update URL config');
  }

  return response.json();
};

// Delete a single URL config
export const deleteUrlConfig = async (
  accessToken: string,
  urlConfigId: number,
): Promise<{ message: string }> => {
  const response = await fetch(
    `${SERVER_ROUTES.KNOWLEDGE_BASE.URL_CONFIGS}/${urlConfigId}/delete`,
    {
      method: 'DELETE',
      headers: getAuthHeaders({ accessToken: accessToken }),
    },
  );

  if (!response.ok) {
    throw new Error('Failed to delete URL config');
  }

  return response.json();
};
