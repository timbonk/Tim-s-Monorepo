// Row interfaces (accounts_team)

export interface TeamIface {
  id: string;
  org_id: string;
  name: string;
  description: string | null;
  is_default: boolean;
  git_sync_enabled: boolean;
  github_repo_name: string | null;
  created_at: Date;
  updated_at: Date;
}

// Row interfaces (accounts_teammembership)

export interface TeamMembershipIface {
  id: string;
  team_id: string;
  user_id: string;
  user_name: string | null;
  user_email: string | null;
  created_at: Date;
}
