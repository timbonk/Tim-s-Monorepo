import type { SqlTarget } from 'src/pipelines/query-rewriter/types.js';

export type SelectMode = 'conversations' | 'analyses' | 'full' | 'count';

export interface QueryBuilderOptionsIface {
  // What to select
  select: SelectMode;

  // SQL target (defaults to Postgres)
  target?: SqlTarget;

  // Scoping (teamId required)
  teamId: string;

  // Filtering
  luceneQuery?: string;
  dateRange?: { start: Date; end: Date };

  // Pagination (required for non-count queries)
  limit?: number;
  offset?: number;

  // Sorting
  orderBy?: {
    column: string;
    direction: 'ASC' | 'DESC';
  };
}

export interface QueryResultIface {
  sql: string;
  params: unknown[];
}
