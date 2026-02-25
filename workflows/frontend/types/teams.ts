// Team types matching backend serializers and responses

export interface Team {
  id: string;
  name: string;
  description: string;
  is_default: boolean;
  created_at: string;
  member_count: number;
  git_sync_enabled?: boolean;
}

export interface TeamMembership {
  id: string;
  team: string; // team ID
  team_name: string;
  user_id: string;
  user_name?: string;
  user_email?: string;
  created_at: string;
}

// Session team info from backend (NOT active team selection)
export interface SessionTeamInfo {
  default_team_id: string | null;
  default_team_name: string;
  available_teams: Array<{
    id: string;
    name: string;
    description: string;
    is_default: boolean;
    member_count: number;
    created_at: string | null;
    git_sync_enabled?: boolean;
  }>;
}

export interface TeamMember {
  user_id: string;
  user_name?: string;
  user_email?: string;
  created_at: string;
  team_name: string;
  team_id: string;
}

// API Response types
export interface GetMyTeamsResponse extends Array<Team> {}

export interface GetTeamMembersResponse {
  members: TeamMember[];
}

export interface GetTeamMembershipsResponse extends Array<TeamMembership> {}

export interface GetTeamsResponse extends Array<Team> {}

// Git Sync job status enum
export enum GitJobStatus {
  PENDING = 'PENDING',
  PROCESSING = 'PROCESSING',
  COMPLETED = 'COMPLETED',
  FAILED = 'FAILED',
  CANCELLED = 'CANCELLED',
}

// Git Sync types
export interface GitSyncItemDetail {
  name: string;
  template_id?: string;
  agent_id?: string;
  version_id?: string;
  id?: string;
  version?: number;
  status: 'new_template' | 'new_version' | 'created' | 'unchanged' | 'updated';
  is_new_template?: boolean;
  policy_type?: string;
  kind?: string;
  method?: string;
}

export interface GitSyncDetails {
  agents: GitSyncItemDetail[];
  shared_policies: GitSyncItemDetail[];
  shared_code: GitSyncItemDetail[];
  actions: GitSyncItemDetail[];
}

export interface GitSyncError {
  type: string;
  id: string;
  name?: string;
  error: string;
}

export interface GitSyncWarning {
  type: string;
  resource_type: string;
  resource_id: string;
  parent_type: string;
  parent_id: string;
  message: string;
}

export interface GitPullResponse {
  status: GitJobStatus;
  message?: string;
  summary?: {
    agents_created: number;
    agents_skipped: number;
    shared_policies_created: number;
    shared_policies_skipped: number;
    shared_code_created: number;
    shared_code_skipped: number;
    actions_created: number;
    actions_unchanged: number;
    errors: GitSyncError[];
    warnings: GitSyncWarning[];
    details: GitSyncDetails;
  };
}

export interface TeamRepoInfo {
  repo_name: string | null;
  clone_url_https: string | null;
  clone_url_ssh: string | null;
  created_at?: string;
  message?: string;
}
