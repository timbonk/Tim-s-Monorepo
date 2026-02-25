export enum CustomFieldScope {
  TEAM = 'TEAM',
  TEMPLATE = 'TEMPLATE',
  AGENT = 'AGENT',
}

export enum CustomFieldType {
  STRING = 'string',
  NUMBER = 'number',
  BOOLEAN = 'boolean',
  SELECTOR = 'selector',
  OBJECT = 'object',
}

// Import ReasoningEffort for use in type definitions
import { ReasoningEffort } from './types/constants';

export interface CustomFieldAttachmentInfo {
  attachment_id?: string | null;
  enabled?: boolean;
  scope: CustomFieldScope;
  org_id: string;
  team_id?: string | null;
  team_name?: string | null;
  agent_template_id?: string | null;
  agent_id?: string | null;
  agent_name?: string | null;
  agent_version_label?: string | null;
}

export interface BaseCustomField {
  id?: string;
  name: string;
  description: string;
  is_archived?: boolean;
  archived?: boolean;
  examples?: string[];
  attachments?: CustomFieldAttachmentInfo[];
  // Whether the field participates in AQA Rubrics
  used_in_rubrics?: boolean;
  is_premium?: boolean;
  premium_system_prompt?: string;
  premium_user_message?: string;
  // Extensible model configuration (applied for rubrics now; may expand later)
  llm_model_config?: {
    model?: string | null;
    reasoning_effort?: ReasoningEffort | null;
  };
  // Whether this rubric is evaluated per assistant message instead of per conversation
  is_message_level?: boolean;
  // Whether this field is computed by PCC code, not LLM extraction
  is_computed?: boolean;
}

export interface StandardCustomField extends BaseCustomField {
  field_type: CustomFieldType.STRING | CustomFieldType.NUMBER | CustomFieldType.BOOLEAN;
}

export interface SelectorCustomField extends BaseCustomField {
  field_type: CustomFieldType.SELECTOR;
  options?: string[];
}

export interface ObjectCustomField extends BaseCustomField {
  field_type: CustomFieldType.OBJECT;
  schema?: Record<string, any>;
}

export type CustomField = StandardCustomField | SelectorCustomField | ObjectCustomField;

// Re-export constants for convenience
export { CUSTOM_FIELD_STATUS, type CustomFieldStatus, ReasoningEffort } from './types/constants';

export interface CustomFieldAttachmentScopePayload {
  scope: CustomFieldScope;
  team_id?: string;
  agent_template_id?: string;
  agent_id?: string;
}

export interface UserAccessContext {
  teamId: string;
  isOrgAdmin: boolean;
  teamAgentIds: Set<string>;
}

export interface AttachmentOperation {
  type: 'add' | 'update' | 'remove';
  attachment: CustomFieldAttachmentInfo;
  scopePayload: CustomFieldAttachmentScopePayload;
}

export const SCOPE_HIERARCHY_ORDER: Record<CustomFieldScope, number> = {
  [CustomFieldScope.TEAM]: 0,
  [CustomFieldScope.TEMPLATE]: 1,
  [CustomFieldScope.AGENT]: 2,
};

export const SCOPE_FIELD_MAPPING = {
  [CustomFieldScope.TEAM]: 'team_id',
  [CustomFieldScope.TEMPLATE]: 'agent_template_id',
  [CustomFieldScope.AGENT]: 'agent_id',
} as const;

/**
 * Type for objects that might have archive status flags
 */
type ArchivableEntity = {
  is_archived?: boolean;
  archived?: boolean;
};

/**
 * Returns true if a custom field is archived (supports multiple flag names).
 * Type-safe function that only accepts objects with archive status properties.
 */
export const isCustomFieldArchived = (customField: CustomField | ArchivableEntity): boolean => {
  return customField.is_archived === true || customField.archived === true;
};

export interface BackfillCustomFieldRequest {
  custom_field_id: string;
  ticket_medium: 'voice' | 'chat' | 'email';
  limit?: number;
  overwrite?: boolean;
}

export interface BackfillCustomFieldResponse {
  // Normal mode
  job_id?: string;
  accepted?: number;
  // Dry run mode
  preview?: Array<{
    ticket_id: string;
    extracted_value?: any;
    error?: string;
    success: boolean;
  }>;
  stats?: {
    sampled: number;
    successful: number;
    failed: number;
    total_available: number;
  };
}
