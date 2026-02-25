import { SERVER_ROUTES } from '@/app/routes';
import { getAuthHeaders } from '@/lib/api-headers';
import type {
  SharedPolicyTemplate,
  SharedPolicyVersion,
  CreateSharedPolicyTemplatePayload,
  UpdateSharedPolicyTemplatePayload,
  AttachSharedPolicyPayload,
  AttachSharedPolicyResponse,
  DetachSharedPolicyPayload,
  DetachSharedPolicyResponse,
} from './types';

export const listSharedPolicyTemplates = async (
  accessToken: string,
  teamId?: string,
): Promise<SharedPolicyTemplate[]> => {
  const url = teamId
    ? `${SERVER_ROUTES.AGENTS.SHARED_POLICIES_TEMPLATES_LIST}?team_id=${encodeURIComponent(teamId)}`
    : SERVER_ROUTES.AGENTS.SHARED_POLICIES_TEMPLATES_LIST;
  const res = await fetch(url, {
    headers: getAuthHeaders({ accessToken: accessToken, contentType: '', teamId: teamId }),
    cache: 'no-store',
  });
  if (!res.ok) throw new Error(`Failed to fetch templates: ${res.status}`);
  return res.json();
};

export const createSharedPolicyTemplate = async (
  accessToken: string,
  payload: CreateSharedPolicyTemplatePayload,
): Promise<SharedPolicyTemplate> => {
  const res = await fetch(SERVER_ROUTES.AGENTS.SHARED_POLICIES_TEMPLATES_CREATE, {
    method: 'POST',
    headers: getAuthHeaders({ accessToken: accessToken }),
    // Do not default section_type; require UI to send selected type explicitly
    body: JSON.stringify(payload),
  });
  const json = await res.json();
  if (!res.ok) throw new Error(json?.error || `Failed to create template: ${res.status}`);
  return json;
};

export const updateSharedPolicyTemplate = async (
  accessToken: string,
  templateId: string,
  payload: UpdateSharedPolicyTemplatePayload,
): Promise<SharedPolicyTemplate> => {
  const res = await fetch(`${SERVER_ROUTES.AGENTS.SHARED_POLICIES_TEMPLATES_UPDATE}`, {
    method: 'POST',
    headers: getAuthHeaders({ accessToken: accessToken }),
    body: JSON.stringify({ ...payload, template_id: templateId }),
  });
  const json = await res.json();
  if (!res.ok) throw new Error(json?.error || `Failed to update template: ${res.status}`);
  return json;
};

export const publishSharedPolicyTemplate = async (
  accessToken: string,
  templateId: string,
): Promise<SharedPolicyVersion> => {
  const res = await fetch(`${SERVER_ROUTES.AGENTS.SHARED_POLICIES_TEMPLATES_PUBLISH}`, {
    method: 'POST',
    headers: getAuthHeaders({ accessToken: accessToken }),
    body: JSON.stringify({ template_id: templateId }),
  });
  const json = await res.json();
  if (!res.ok) throw new Error(json?.error || `Failed to publish template: ${res.status}`);
  return json;
};

export const deleteSharedPolicyTemplate = async (
  accessToken: string,
  templateId: string,
): Promise<{ success: boolean; deleted_template_id: string; name: string }> => {
  const res = await fetch(`${SERVER_ROUTES.AGENTS.SHARED_POLICIES_TEMPLATES_DELETE}`, {
    method: 'POST',
    headers: getAuthHeaders({ accessToken: accessToken }),
    body: JSON.stringify({ template_id: templateId }),
  });
  const json = await res.json();
  if (!res.ok) throw new Error(json?.error || `Failed to delete template: ${res.status}`);
  return json;
};

export const getTemplateVersions = async (
  accessToken: string,
  templateId: string,
): Promise<SharedPolicyVersion[]> => {
  const res = await fetch(
    `${SERVER_ROUTES.AGENTS.SHARED_POLICIES_TEMPLATES_VERSIONS}?template_id=${encodeURIComponent(templateId)}`,
    {
      headers: getAuthHeaders({ accessToken: accessToken, contentType: '' }),
      cache: 'no-store',
    },
  );
  const json = await res.json();
  if (!res.ok) throw new Error(json?.error || `Failed to get versions: ${res.status}`);
  return json;
};

export const attachSharedPolicy = async (
  accessToken: string,
  payload: AttachSharedPolicyPayload,
): Promise<AttachSharedPolicyResponse> => {
  const res = await fetch(SERVER_ROUTES.AGENTS.SHARED_POLICIES_ATTACH, {
    method: 'POST',
    headers: getAuthHeaders({ accessToken: accessToken }),
    body: JSON.stringify(payload),
  });
  const json = await res.json();
  if (!res.ok) throw new Error(json?.error || `Failed to attach: ${res.status}`);
  return json;
};

export const detachSharedPolicy = async (
  accessToken: string,
  payload: DetachSharedPolicyPayload,
): Promise<DetachSharedPolicyResponse> => {
  const res = await fetch(SERVER_ROUTES.AGENTS.SHARED_POLICIES_DETACH, {
    method: 'POST',
    headers: getAuthHeaders({ accessToken: accessToken }),
    body: JSON.stringify(payload),
  });
  const json = await res.json();
  if (!res.ok) throw new Error(json?.error || `Failed to detach: ${res.status}`);
  return json;
};

export const bulkUpdateAgentsToLatestVersion = async (
  accessToken: string,
  templateId: string,
  attachedAgents: Array<{ agent_id: string; pinned_version_id: string | null }>,
  latestVersionId: string,
): Promise<{
  updated: number;
  skipped: number;
  errors: Array<{ agent_id: string; error: string }>;
}> => {
  const updatePromises = attachedAgents.map(async (agent) => {
    // Skip if already on latest version
    if (agent.pinned_version_id === latestVersionId) {
      return { status: 'skipped', agent_id: agent.agent_id };
    }

    try {
      await attachSharedPolicy(accessToken, {
        agent_id: agent.agent_id,
        template_id: templateId,
        version_id: latestVersionId,
      });
      return { status: 'updated', agent_id: agent.agent_id };
    } catch (error) {
      return {
        status: 'error',
        agent_id: agent.agent_id,
        error: error instanceof Error ? error.message : 'Unknown error',
      };
    }
  });

  const results = await Promise.all(updatePromises);

  return {
    updated: results.filter((r) => r.status === 'updated').length,
    skipped: results.filter((r) => r.status === 'skipped').length,
    errors: results
      .filter((r) => r.status === 'error')
      .map((r) => ({ agent_id: r.agent_id, error: r.error || 'Unknown error' })),
  };
};

export const updateVersionInternalMetadata = async (
  accessToken: string,
  payload: {
    version_id: string;
    summary?: string;
    scenario_prompt?: string;
    runtime_condition_expr?: string;
  },
): Promise<{ success: boolean }> => {
  const res = await fetch(SERVER_ROUTES.AGENTS.SHARED_POLICIES_VERSION_UPDATE_INTERNAL, {
    method: 'POST',
    headers: getAuthHeaders({ accessToken: accessToken }),
    body: JSON.stringify(payload),
  });
  const json = await res.json();
  if (!res.ok) throw new Error(json?.error || `Failed to update: ${res.status}`);
  return json;
};

// Note: use teams module hooks/actions instead of duplicating here
