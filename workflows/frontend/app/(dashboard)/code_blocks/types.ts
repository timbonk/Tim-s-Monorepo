export enum SharedCodeKind {
  POST_CONVERSATION = 'post_conversation',
  EXECUTABLE_BLOCK = 'executable_block',
}

export enum PublishStatus {
  DRAFT = 'draft',
  PUBLISHED = 'published',
  ARCHIVED = 'archived',
}

export type SharedCodeTemplate = {
  id: string;
  name: string;
  description?: string;
  org_id: string;
  team_id?: string | null;
  kind: SharedCodeKind;
  is_active: boolean;
  created_at: string;
  updated_at: string;
};

export type SharedCodeVersion = {
  id: string;
  template_id: string;
  version: number | null;
  is_draft: boolean;
  status: PublishStatus;
  code: string;
  input_schema?: unknown;
  commit_message?: string;
  created_at: string;
  created_by_id?: string;
  created_by_name?: string;
};

export type PaginatedResponse<T> = {
  results: T[];
  pagination: {
    page: number;
    items_per_page: number;
    total: number;
    pages: number;
  };
};

// Filters for listing shared code templates
export type CodeBlocksFilter = {
  page?: number;
  items_per_page?: number;
  search?: string;
  kind?: SharedCodeKind;
  include_inactive?: boolean;
};
