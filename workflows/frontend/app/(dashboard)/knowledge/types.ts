import { SortBy } from '../dashboard/types';

export type S3PreSignedUrl = {
  url: string;
  fields: Record<string, string>;
  file_name: string;
};

export type KBDocument = {
  id: string;
  content: string;
  created_at: number;
  source: string;
  tags: string[];
  title: string;
  updated_at: number;
};

export type KBDocumentAuditEventType = 'edit' | 'delete' | 'restore';

export type KBDocumentSnapshot = {
  id: string;
  content: string;
  created_at: number;
  source: string;
  tags: string[];
  title: string;
  updated_at: number;
};

export type KBDocumentAuditLog = {
  id: string;
  document_id: string;
  event_type: KBDocumentAuditEventType;
  performed_by_id: string;
  performed_by_name: string;
  before_snapshot: KBDocumentSnapshot | null;
  after_snapshot: KBDocumentSnapshot | null;
  metadata: Record<string, unknown>;
  created_at: number;
};

export type KnowledgeBase = {
  created_at: number;
  description?: string;
  documents: KBDocument[];
  id: string;
  name: string;
  tasks: DocumentUploadTask[];
  updated_at: number;
  document_count: number;
  team?: string | null;
};

export enum KBDocumentsTaskStatus {
  STARTED = 'STARTED',
  COMPLETED = 'COMPLETED',
  PROCESSING = 'PROCESSING',
  FAILED = 'FAILED',
  NOT_FOUND = 'NOT_FOUND',
}

export type DocumentUploadTask = {
  id: string;
  created_at: number;
  external_job_id: string;
  status: KBDocumentsTaskStatus;
  updated_at: number;
};

export interface KnowledgeBaseFilters {
  page: number;
}

export interface DocumentFilter {
  search_term: string;
  selected_tags: string[];
  sort_field: SortField;
  sort_direction: SortDirection;
  page: number;
  items_per_page: number;
}

export interface Pagination {
  total: number;
  total_unfiltered: number;
  page: number;
  items_per_page: number;
  total_pages: number;
  has_next: boolean;
  has_previous: boolean;
}

export interface DocumentResponse {
  documents: KBDocument[];
  pagination: Pagination;
}

export interface DocumentVersionsResponse {
  versions: KBDocumentAuditLog[];
  pagination: {
    total: number;
    page: number;
    items_per_page: number;
    total_pages: number;
    has_next: boolean;
    has_previous: boolean;
  };
}

export type SearchMode = 'doc' | 'source';
export type SortField = 'title' | 'updated_at' | 'source';
export type SortDirection = 'asc' | 'desc';

export type CrawlOptions = {
  sitemap_only: boolean;
  include_subdomains?: boolean;
  max_urls: number;
  path_filters?: string[];
  exclude_patterns?: string[];
  depth_limit?: number;
};

export type ScrapeFrequency = 'weekly' | 'monthly';

export type UrlConfig = {
  id?: number; // Only present in responses
  url: string;
  frequency: ScrapeFrequency;
  crawl_options: CrawlOptions;
};

export type CreateUrlConfigsRequest = {
  knowledge_base_id: string;
  urls: UrlConfig[];
};

export type UpdateUrlConfigRequest = {
  url?: string;
  frequency?: ScrapeFrequency;
  crawl_options?: CrawlOptions;
};
