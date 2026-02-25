// Extensible list of allowed policy types for creation/update
export const SHARED_POLICY_TYPES = [
  'SCENARIO',
  // Add future types here, e.g. 'GUARDRAILS', 'FILTER', ...
] as const;

export type SharedPolicyType = (typeof SHARED_POLICY_TYPES)[number];

// Common enums for page state and UI selections
export enum SharedPolicyDialogStep {
  METADATA = 'metadata',
  CONTENT = 'content',
}

// SharedPolicyScope enum removed - all policies are now team-scoped

export enum VersionViewType {
  DRAFT = 'draft',
}

export interface BlockNotePayload {
  name?: string;
  blocks: any[]; // BlockNote blocks - must be any to work with MarkdownEditor component
}

export interface SharedPolicyVersion {
  id: string;
  version: number;
  blocks_snapshot: BlockNotePayload | null;
  runtime_condition_expr?: string;
  created_at?: string | number;
  computed?: Record<string, any> | null; // Computed metadata from Jobs service - dynamic structure
}

export interface AttachedAgent {
  agent_id: string;
  agent_name: string;
  agent_version: string;
  template_id: string;
  is_draft: boolean;
  is_live: boolean;
  is_in_experiment: boolean;
  pinned_version_id: string | null;
  pinned_version_number: number | null;
  is_using_latest: boolean;
  attachment_id: string;
}

export interface SharedPolicyTemplate {
  id: string;
  org_id: string;
  team_id: string | null;
  name: string;
  description: string;
  blocks_draft: BlockNotePayload | null;
  draft_runtime_condition_expr?: string;
  created_by_id: string;
  created_at: string;
  updated_at: string;
  attachments_count: number;
  policy_type: SharedPolicyType;
  versions: SharedPolicyVersion[];
  attached_agents?: AttachedAgent[];
  attached_agents_count?: number;
}

export interface CreateSharedPolicyTemplatePayload {
  name: string;
  description?: string;
  team_id?: string | null;
  policy_type: SharedPolicyType;
  blocks_draft?: BlockNotePayload;
  runtime_condition_expr?: string;
}

export interface UpdateSharedPolicyTemplatePayload {
  name?: string;
  description?: string;
  team_id?: string | null;
  policy_type?: SharedPolicyType;
  blocks_draft?: BlockNotePayload;
  runtime_condition_expr?: string;
}

export interface AttachSharedPolicyPayload {
  agent_id: string;
  template_id: string;
  version_id: string;
}

export interface AttachSharedPolicyResponse {
  success: boolean;
  attachment_id: string;
  agent_id: string;
  template_id: string;
  pinned_version_id: string | null;
}

export interface DetachSharedPolicyPayload {
  agent_id: string;
  template_id: string;
}

export interface DetachSharedPolicyResponse {
  success: boolean;
  deleted: boolean;
  agent_id: string;
  template_id: string;
}
