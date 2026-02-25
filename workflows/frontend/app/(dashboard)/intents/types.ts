export interface Tag {
  id: string;
  name: string;
  description: string;
  intent_id?: string;
  created_at?: number;
  updated_at?: number;
}

export interface Intent {
  id?: string;
  name: string;
  description: string;
  /**
   * Null for global intents, otherwise the AgentTemplate ID this intent is scoped to.
   */
  agent_template_id?: string | null;
  /** Team scoping for intents */
  team_id?: string;
  created_at?: number;
  updated_at?: number;
}
