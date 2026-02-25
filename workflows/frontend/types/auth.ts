import { ExperimentStatus } from '@/app/(dashboard)/agents/types';
import { TicketMedium, DashboardView } from '@/app/(dashboard)/dashboard/types';
import { SessionTeamInfo } from './teams';
import { TicketsTableView } from '@/app/(dashboard)/tickets/types';

export interface OrgConfigs {
  ticket_mediums?: TicketMedium[];
  dashboard_views?: DashboardView[];
  experiments: OrgConfigExperiment[];
  experiment_agent_versions: Record<string, Record<string, OrgConfigExperimentAgentVersion>>;
  agent_versions?: AgentVersionConfig[];
  tickets_table_views?: TicketsTableView[];
  is_beta?: boolean;
  is_amazon_connect?: boolean;
  // Enable Policies markdown export (SOP download)
  is_policies_markdown_export_enabled?: boolean;
  logo_url?: string;
  team_info?: SessionTeamInfo; // Session team info (default team + available teams)
  // Optional Atlas template id for Analytics chat
  atlas_template_id?: string;
}

export interface OrgConfigExperiment {
  experiment_id: string;
  experiment_name: string;
  ticket_medium: string;
  status: ExperimentStatus;
}

export enum OrgConfigExperimentRole {
  CONTROL = 'control',
  VARIANT = 'variant',
}

export interface OrgConfigExperimentAgentVersion {
  role: OrgConfigExperimentRole;
  agent_id: string;
  agent_template_id: string;
  traffic_percentage: number;
}

export interface AgentVersionConfig {
  agent_name: string;
  agent_template_id: string;
  agent_type: string;
  agent_versions: AgentVersion[];
}

export interface AgentVersion {
  agent_id: string;
  version: string;
  is_draft: boolean;
  is_live: boolean;
  commit_message: string;
}

// Enum defining authorization roles in order of increasing privilege
export enum AuthRole {
  VIEWER = 'Viewer',
  MEMBER = 'Member',
  ADMIN = 'Admin',
  OWNER = 'Owner',
  INTERNAL_OWNER = 'Internal Owner',
}
