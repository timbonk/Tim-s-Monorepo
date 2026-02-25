import { SERVER_ROUTES } from '@/app/routes';
import { Tag, Intent } from './types';
import { useActiveTeamHeader } from '@/hooks/useTeams';
import { getAuthHeaders } from '@/lib/api-headers';

export const addTag = async (
  accessToken: string,
  tagData: Tag,
  teamId?: string,
): Promise<{ success: boolean }> => {
  const body: { name: string; description: string; intent_id?: string; team_id?: string } = {
    name: tagData.name,
    description: tagData.description,
    intent_id: tagData.intent_id,
    team_id: teamId,
  };

  const response = await fetch(SERVER_ROUTES.TAGS.ADD_TAG, {
    method: 'POST',
    headers: getAuthHeaders({ accessToken: accessToken }),
    body: JSON.stringify(body),
  });

  if (!response.ok) {
    const errorData = await response.json();
    throw new Error(errorData.error || 'Failed to add tag');
  }

  return await response.json();
};

export const deleteTag = async (
  accessToken: string,
  tagData: Tag,
  teamId?: string,
): Promise<{ success: boolean }> => {
  const body = {
    id: tagData.id,
    ...(teamId ? { team_id: teamId } : {}),
  };

  const response = await fetch(SERVER_ROUTES.TAGS.DELETE_TAG, {
    method: 'POST',
    headers: getAuthHeaders({ accessToken: accessToken }),
    body: JSON.stringify(body),
  });

  if (!response.ok) {
    const errorData = await response.json();
    throw new Error(errorData.error || 'Failed to delete tag');
  }

  return await response.json();
};

export const updateTag = async (
  accessToken: string,
  tagData: Tag,
  teamId?: string,
): Promise<{ success: boolean }> => {
  const body = {
    id: tagData.id,
    name: tagData.name,
    description: tagData.description,
    intent_id: tagData.intent_id,
    ...(teamId ? { team_id: teamId } : {}),
  };

  const response = await fetch(SERVER_ROUTES.TAGS.UPDATE_TAG, {
    method: 'POST',
    headers: getAuthHeaders({ accessToken: accessToken }),
    body: JSON.stringify(body),
  });

  if (!response.ok) {
    const errorData = await response.json();
    throw new Error(errorData.error || 'Failed to update tag');
  }

  return await response.json();
};

export const getAllTags = async (accessToken: string, teamId?: string): Promise<Tag[]> => {
  const qs = teamId ? `?team_id=${encodeURIComponent(teamId)}` : '';
  const response = await fetch(`${SERVER_ROUTES.TAGS.GET_ALL_TAGS}${qs}`, {
    method: 'GET',
    headers: getAuthHeaders({ accessToken: accessToken }),
  });

  if (!response.ok) {
    const errorData = await response.json();
    throw new Error(errorData.error || 'Failed to get all tags');
  }

  return await response.json();
};

interface GetAllIntentsArgsIface {
  accessToken: string;
  agentTemplateId?: string | null;
  fetchAllTemplates?: boolean;
  teamId?: string;
}

// Intent API functions
// Fetch intents filtered by optional agentTemplateId (null for global)
export const getAllIntents = async (args: GetAllIntentsArgsIface): Promise<Intent[]> => {
  const { accessToken, agentTemplateId, fetchAllTemplates, teamId } = {
    fetchAllTemplates: true,
    ...args,
  };
  const params = new URLSearchParams();
  if (fetchAllTemplates && !agentTemplateId) {
    params.set('all_templates', 'true');
  }
  if (agentTemplateId) {
    params.set('agent_template_id', agentTemplateId);
  }
  if (teamId) {
    params.set('team_id', teamId);
  }
  const qs = params.toString() ? `?${params.toString()}` : '';
  const response = await fetch(`${SERVER_ROUTES.TAGS.GET_ALL_INTENTS}${qs}`, {
    method: 'GET',
    headers: getAuthHeaders({ accessToken: accessToken }),
  });

  if (!response.ok) {
    const errorData = await response.json();
    throw new Error(errorData.error || 'Failed to get all intents');
  }

  return await response.json();
};

export const addIntent = async (
  accessToken: string,
  intentData: Intent,
): Promise<{ success: boolean }> => {
  const body: Record<string, any> = {
    name: intentData.name,
    description: intentData.description,
  };

  if (intentData.agent_template_id != null) {
    body.agent_template_id = intentData.agent_template_id;
  }

  if (intentData.team_id !== undefined) {
    body.team_id = intentData.team_id; // may be undefined if server resolves default
  }

  const response = await fetch(SERVER_ROUTES.TAGS.CREATE_INTENT, {
    method: 'POST',
    headers: getAuthHeaders({ accessToken: accessToken }),
    body: JSON.stringify(body),
  });

  if (!response.ok) {
    const errorData = await response.json();
    throw new Error(errorData.error || 'Failed to add intent');
  }

  return await response.json();
};

export const updateIntent = async (
  accessToken: string,
  intentData: Intent,
): Promise<{ success: boolean }> => {
  const body: Record<string, any> = {
    id: intentData.id,
    name: intentData.name,
    description: intentData.description,
    ...(intentData.team_id ? { team_id: intentData.team_id } : {}),
  };

  if (intentData.agent_template_id !== undefined) {
    body.agent_template_id = intentData.agent_template_id;
  }

  const response = await fetch(SERVER_ROUTES.TAGS.UPDATE_INTENT, {
    method: 'POST',
    headers: getAuthHeaders({ accessToken: accessToken }),
    body: JSON.stringify(body),
  });

  if (!response.ok) {
    const errorData = await response.json();
    throw new Error(errorData.error || 'Failed to update intent');
  }

  return await response.json();
};

export const deleteIntent = async (
  accessToken: string,
  intentData: Intent,
): Promise<{ success: boolean }> => {
  const body: Record<string, any> = {
    id: intentData.id,
    ...(intentData.team_id ? { team_id: intentData.team_id } : {}),
  };

  const response = await fetch(SERVER_ROUTES.TAGS.DELETE_INTENT, {
    method: 'POST',
    headers: getAuthHeaders({ accessToken: accessToken }),
    body: JSON.stringify(body),
  });

  if (!response.ok) {
    const errorData = await response.json();
    throw new Error(errorData.error || 'Failed to delete intent');
  }

  return await response.json();
};
