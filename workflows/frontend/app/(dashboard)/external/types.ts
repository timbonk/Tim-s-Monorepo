export type AuthService = 'zendesk' | 'slack';

export interface Integration {
  id: AuthService;
  name: string;
  description: string;
  logo: React.ElementType;
  connected: boolean;
  website: string;
}

// Slack routing types
export interface SlackRoute {
  id: string;
  team_id: string;
  channel_id: string | null;
  channel_name: string | null;
  agent_template_id: string;
  agent_template_name?: string;
  agent_id?: string | null;
  agent_version?: number | null;
  effective_agent_id?: string | null;
  updated_at?: string;
}

export interface SlackRoutesResponse {
  team_id?: string;
  default_route?: SlackRoute | null;
  channel_routes?: SlackRoute[];
  self_dm_route?: SlackRoute | null;
  self_dm_channel_id?: string | null;
}

export interface SlackChannel {
  id: string;
  name: string;
  is_private?: boolean;
  is_member?: boolean;
  is_im?: boolean;
  num_members?: number;
  purpose?: string;
  topic?: string;
}

export interface SlackChannelsResponse {
  channels: SlackChannel[];
  next_cursor?: string;
}

// Slack API request/params types
export interface SlackSetDefaultRouteBody {
  agent_template_id: string;
  agent_id?: string;
}

export interface SlackUpsertChannelRouteBody {
  channel_id?: string;
  channel_name?: string;
  agent_template_id: string;
  agent_id?: string;
  for_self?: boolean;
}

export type SlackDeleteChannelRoutePayload = string | { channel_id?: string; for_self?: boolean };

export interface SlackListChannelsParams {
  types?: string;
  limit?: number;
  cursor?: string;
  q?: string;
}

// Component prop types
export interface IntegrationCardProps {
  integration: Integration;
}

export interface IntegrationModalProps {
  integration: Integration;
  isOpen: boolean;
  onClose: () => void;
  setZendeskModalOpen: (open: boolean) => void;
}

export interface ZendeskAuthModalProps {
  isOpen: boolean;
  onClose: () => void;
}
