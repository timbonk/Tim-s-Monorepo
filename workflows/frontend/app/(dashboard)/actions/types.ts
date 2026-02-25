export interface DataInput {
  format: 'text' | 'number' | 'boolean' | 'object';
  name: string;
  description: string;
  optional: boolean;
  fetch_from_store: boolean;
  json_schema?: Record<string, any>;
}

export interface AuthHeader {
  key: string;
  value: string;
}

export enum ActionTab {
  ABOUT = 'about',
  API = 'api',
  TEST = 'test',
  PREVIEW = 'preview',
}

// Version row (draft or committed)
export interface LLMActionVersion {
  id: string;
  version: number | null; // null = draft
  method: 'GET' | 'POST' | 'PUT' | 'DELETE';
  url: string;
  headers: AuthHeader[];
  input_schema?: Record<string, any>;
  tested_fields?: string[];
  tested: boolean;
  content_hash: string;
  published_at: number | null;
  created_at: number;
  updated_at: number;
}

// Minimal template shape returned by the list endpoint
export interface LLMActionTemplateSummary {
  id: string;
  name: string;
  description: string;
  versions_count: number;
  updated_at: number;
}

// Template shape for the attach-actions modal (includes version summary with url)
export interface LLMActionTemplateAttachSummary {
  id: string;
  org_id: string;
  team_id: string;
  name: string;
  description: string;
  user_id: string;
  versions_count: number;
  has_draft: boolean;
  latest_version_summary: {
    id: string;
    method: 'GET' | 'POST' | 'PUT' | 'DELETE';
    url: string;
  } | null;
  draft_method: 'GET' | 'POST' | 'PUT' | 'DELETE' | null;
  created_at: number;
  updated_at: number;
}

// Full template (returned by detail endpoint)
export interface LLMActionTemplate {
  id: string;
  org_id: string;
  team_id: string;
  name: string;
  description: string;
  user_id: string;
  draft: LLMActionVersion | null;
  versions_count: number;
  latest_version: LLMActionVersion | null;
  has_draft: boolean;
  attachments_count: number;
  created_at: number;
  updated_at: number;
}

// DEPRECATED: Kept for backward compat with old endpoints
export interface LLMAction {
  id: string;
  template?: string; // Stable template identity — survives version republishes and renames
  name: string;
  description: string;
  method: 'GET' | 'POST' | 'PUT' | 'DELETE';
  url: string;
  headers: AuthHeader[];
  input_schema?: Record<string, any>;
  team?: string;
  team_id?: string;

  created_at: number;
  updated_at: number;

  // Todo: add created_by
  created_by?: string;

  status: 'LIVE' | 'DRAFT';
  is_available_to_llm: boolean;
}

export interface TestActionResponse {
  status_code: number;
  data: any;
  error?: string;
  duration?: number;
}

export const DEFAULT_INPUT_SCHEMA = {
  type: 'object',
  properties: {},
};

type UnknownError = Error | unknown;
