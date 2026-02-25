import { SERVER_ROUTES } from '@/app/routes';
import { toast } from 'sonner';
import { getAuthHeaders } from '@/lib/api-headers';
import {
  Team,
  TeamMember,
  TeamMembership,
  GetMyTeamsResponse,
  GetTeamMembersResponse,
  GetTeamMembershipsResponse,
  GetTeamsResponse,
  TeamRepoInfo,
} from '@/types/teams';

export const getMyTeams = async (accessToken: string): Promise<GetMyTeamsResponse> => {
  const response = await fetch(SERVER_ROUTES.ACCOUNTS.GET_MY_TEAMS, {
    method: 'GET',
    headers: getAuthHeaders({ accessToken: accessToken }),
  });

  if (!response.ok) {
    toast.error('Failed to load your teams. Please try again.');
    throw new Error(`Failed to fetch user teams: ${response.statusText}`);
  }

  return response.json();
};

export const getTeamMembers = async (
  accessToken: string,
  teamId: string,
): Promise<GetTeamMembersResponse> => {
  const response = await fetch(`${SERVER_ROUTES.ACCOUNTS.GET_TEAM_MEMBERS}?team_id=${teamId}`, {
    method: 'GET',
    headers: getAuthHeaders({ accessToken: accessToken, contentType: '' }),
  });

  if (!response.ok) {
    if (response.status === 403) {
      toast.error("You don't have permission to view this team's members.");
    } else {
      toast.error('Failed to load team members. Please try again.');
    }
    throw new Error(`Failed to fetch team members: ${response.statusText}`);
  }

  return response.json();
};

export const getTeams = async (accessToken: string): Promise<GetTeamsResponse> => {
  const response = await fetch(SERVER_ROUTES.ACCOUNTS.GET_TEAMS, {
    method: 'GET',
    headers: getAuthHeaders({ accessToken: accessToken, contentType: '' }),
  });

  if (!response.ok) {
    toast.error('Failed to load teams. Please try again.');
    throw new Error(`Failed to fetch teams: ${response.statusText}`);
  }

  return response.json();
};

export const getTeamMemberships = async (
  accessToken: string,
): Promise<GetTeamMembershipsResponse> => {
  const response = await fetch(SERVER_ROUTES.ACCOUNTS.GET_TEAM_MEMBERSHIPS, {
    method: 'GET',
    headers: getAuthHeaders({ accessToken: accessToken, contentType: '' }),
  });

  if (!response.ok) {
    toast.error('Failed to load team memberships. Please try again.');
    throw new Error(`Failed to fetch team memberships: ${response.statusText}`);
  }

  return response.json();
};

export const createTeam = async (accessToken: string, name: string, description?: string) => {
  const response = await fetch(SERVER_ROUTES.ACCOUNTS.CREATE_TEAM, {
    method: 'POST',
    headers: getAuthHeaders({ accessToken: accessToken }),
    body: JSON.stringify({ name, description }),
  });

  if (!response.ok) {
    const err = await response.json().catch(() => ({}));
    throw new Error(err?.error || 'Failed to create team');
  }

  return response.json();
};

export const deleteTeam = async (accessToken: string, teamId: string) => {
  const response = await fetch(`${SERVER_ROUTES.ACCOUNTS.DELETE_TEAM}?team_id=${teamId}`, {
    method: 'DELETE',
    headers: getAuthHeaders({ accessToken: accessToken, contentType: '' }),
  });

  if (!response.ok) {
    const err = await response.json().catch(() => ({}));
    throw new Error(err?.error || 'Failed to delete team');
  }

  return true;
};

export const addTeamMember = async (accessToken: string, teamId: string, userId: string) => {
  const response = await fetch(SERVER_ROUTES.ACCOUNTS.ADD_TEAM_MEMBER, {
    method: 'POST',
    headers: getAuthHeaders({ accessToken: accessToken }),
    body: JSON.stringify({ team_id: teamId, user_id: userId }),
  });

  if (!response.ok) {
    const err = await response.json().catch(() => ({}));
    throw new Error(err?.error || 'Failed to add member');
  }

  return response.json();
};

export const removeTeamMember = async (accessToken: string, teamId: string, userId: string) => {
  const response = await fetch(SERVER_ROUTES.ACCOUNTS.REMOVE_TEAM_MEMBER, {
    method: 'POST',
    headers: getAuthHeaders({ accessToken: accessToken }),
    body: JSON.stringify({ team_id: teamId, user_id: userId }),
  });

  if (!response.ok) {
    const err = await response.json().catch(() => ({}));
    throw new Error(err?.error || 'Failed to remove member');
  }

  return true;
};

// Git Sync Actions - Internal dev only (isDevMode + isGigaML + INTERNAL_OWNER)

export const pushToGit = async (accessToken: string, teamId: string) => {
  const response = await fetch(SERVER_ROUTES.ACCOUNTS.PUSH_TO_GIT, {
    method: 'POST',
    headers: getAuthHeaders({ accessToken: accessToken, teamId: teamId }),
  });

  if (!response.ok) {
    const err = await response.json().catch(() => ({}));
    throw new Error(err?.error || 'Failed to push to git');
  }

  return response.json();
};

export const pullFromGit = async (
  accessToken: string,
  teamId: string,
): Promise<{ job_id: string; message: string }> => {
  const response = await fetch(SERVER_ROUTES.ACCOUNTS.PULL_FROM_GIT, {
    method: 'POST',
    headers: getAuthHeaders({ accessToken: accessToken, teamId: teamId }),
  });

  if (!response.ok) {
    const err = await response.json().catch(() => ({}));
    throw new Error(err?.error || 'Failed to pull from git');
  }

  return response.json();
};

export const updateTeam = async (
  accessToken: string,
  teamId: string,
  updates: { git_sync_enabled?: boolean },
) => {
  const response = await fetch(SERVER_ROUTES.ACCOUNTS.UPDATE_TEAM, {
    method: 'PATCH',
    headers: getAuthHeaders({ accessToken: accessToken, teamId: teamId }),
    body: JSON.stringify(updates),
  });

  if (!response.ok) {
    const err = await response.json().catch(() => ({}));
    throw new Error(err?.error || 'Failed to update team');
  }

  return response.json();
};

export const getJobStatus = async (accessToken: string, jobId: string) => {
  const response = await fetch(`${SERVER_ROUTES.ACCOUNTS.GET_JOB_STATUS}?job_id=${jobId}`, {
    method: 'GET',
    headers: getAuthHeaders({ accessToken: accessToken, contentType: '' }),
  });

  if (!response.ok) {
    throw new Error('Failed to fetch job status');
  }

  return response.json();
};

export const getTeamRepoInfo = async (
  accessToken: string,
  teamId: string,
): Promise<TeamRepoInfo> => {
  const response = await fetch(SERVER_ROUTES.ACCOUNTS.GET_TEAM_REPO_INFO, {
    method: 'GET',
    headers: getAuthHeaders({ accessToken: accessToken, teamId: teamId }),
  });

  if (!response.ok) {
    const err = await response.json().catch(() => ({}));
    throw new Error(err?.error || 'Failed to get repo info');
  }

  return response.json();
};
