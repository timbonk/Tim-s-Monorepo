export type DomainStatus = 'not_started' | 'pending' | 'verified' | 'failed' | 'temporary_failure';

export type DomainCapability = {
  sending?: boolean | 'enabled' | 'disabled';
  receiving?: boolean | 'enabled' | 'disabled';
};

export type DomainRecord = {
  name?: string;
  type?: string;
  ttl?: number;
  value?: string;
  priority?: number;
};

export interface Domain {
  id: string;
  org_id: string;
  team_id?: string | null;
  name: string;
  provider: string;
  provider_domain_id?: string | null;
  region?: string;
  status: DomainStatus;
  records: DomainRecord[];
  capabilities?: DomainCapability;
  custom_return_path?: string | null;
  receiving_mx?: string | null;
  verified_at?: string | null;
  last_synced_at?: string | null;
  created_at?: string;
  updated_at?: string;
}

export interface DomainDeleteResponse {
  domain: Domain;
  deleted: boolean;
  warning?: string;
}

// Email Routing Types
export interface EmailRoute {
  id: string;
  org_id: string;
  team_id: string | null;
  email: string;
  domain_id: string;
  domain_name: string;
  agent_template_id: string;
  agent_template_name: string | null;
  agent_id: string | null;
  effective_agent_id: string | null;
  from_address: string;
  from_name: string;
  created_at: string;
  updated_at: string;
}

export interface EmailRoutesResponse {
  routes: EmailRoute[];
}

export interface CreateEmailRoutePayload {
  email: string;
  domain_id: string;
  agent_template_id: string;
  agent_id?: string | null;
  team_id?: string | null;
  from_address?: string;
  from_name?: string;
}
