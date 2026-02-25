import * as PostgresClient from 'src/clients/postgres/index.js';
import type { ConversationIface, AnalysisIface } from 'src/dal/psql/Analytics.js';
import * as QueryBuilderPipeline from 'src/pipelines/query-builder/index.js';

// select: 'full' returns all conversation + LEFT JOIN'd analysis columns (nullable due to LEFT JOIN)
type TicketListRowIface = ConversationIface & Partial<AnalysisIface>;

interface PaginationArgsIface {
  page: number;
  itemsPerPage: number;
}

interface SortArgsIface {
  column: string;
  direction: 'ASC' | 'DESC';
}

export const listTickets = async (
  teamId: string,
  query: string | null,
  pagination: PaginationArgsIface,
  sort: SortArgsIface,
) => {
  const luceneQuery = query != null && query !== '' ? query : null;

  const dataQuery = QueryBuilderPipeline.buildQuery({
    select: 'full',
    teamId,
    ...(luceneQuery != null && { luceneQuery }),
    limit: pagination.itemsPerPage,
    offset: (pagination.page - 1) * pagination.itemsPerPage,
    orderBy: { column: sort.column, direction: sort.direction },
  });

  const countQuery = QueryBuilderPipeline.buildQuery({
    select: 'count',
    teamId,
    ...(luceneQuery != null && { luceneQuery }),
  });

  const [dataResult, countResult] = await Promise.all([
    PostgresClient.Analytics.query<TicketListRowIface>(dataQuery.sql, dataQuery.params),
    PostgresClient.Analytics.query<{ count: string }>(countQuery.sql, countQuery.params),
  ]);

  const total = parseInt(countResult.rows[0]?.count ?? '0', 10);
  const tickets = dataResult.rows;

  return {
    tickets,
    pagination: {
      total,
      page: pagination.page,
      items_per_page: pagination.itemsPerPage,
      total_pages: Math.ceil(total / pagination.itemsPerPage),
      has_next: pagination.page * pagination.itemsPerPage < total,
      has_previous: pagination.page > 1,
    },
  };
};
