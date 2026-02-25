import type { QueryBuilderOptionsIface, QueryResultIface, SelectMode } from './types.js';
import type { TableName } from 'src/pipelines/query-rewriter/types.js';
import { rewriteLuceneQuery, SqlTarget } from 'src/pipelines/query-rewriter/index.js';
import * as dalPsql from 'src/dal/psql/index.js';

export type { QueryBuilderOptionsIface, QueryResultIface, SelectMode } from './types.js';

// Derive column lists from dalPsql.Analytics.FIELD_METADATA
const CONVERSATION_COLUMNS = Object.values(dalPsql.Analytics.FIELD_METADATA)
  .filter((m) => m.table === 'conversations')
  .map((m) => m.column);

const ANALYSIS_COLUMNS = Object.values(dalPsql.Analytics.FIELD_METADATA)
  .filter((m) => m.table === 'analyses')
  .map((m) => m.column);

// All valid columns for ORDER BY validation (prevents SQL injection)
const VALID_ORDER_COLUMNS = new Set([...CONVERSATION_COLUMNS, ...ANALYSIS_COLUMNS]);

const getSelectClause = (mode: SelectMode): string => {
  switch (mode) {
    case 'conversations':
      return CONVERSATION_COLUMNS.join(', ');
    case 'analyses':
      return ANALYSIS_COLUMNS.join(', ');
    case 'full':
      return [...CONVERSATION_COLUMNS, ...ANALYSIS_COLUMNS].join(', ');
    case 'count':
      return 'COUNT(*) as count';
  }
};

const needsAnalysesJoin = (
  mode: SelectMode,
  tablesUsed: Set<TableName>,
  orderByColumn: string | null,
): boolean => {
  // Always join for analyses or full mode
  if (mode === 'analyses' || mode === 'full') {
    return true;
  }
  // Join if the WHERE clause references analyses columns
  if (tablesUsed.has('analyses')) {
    return true;
  }
  // Join if ORDER BY references an analyses column
  if (orderByColumn != null && orderByColumn.startsWith('a.')) {
    return true;
  }
  return false;
};

export const buildQuery = (options: QueryBuilderOptionsIface): QueryResultIface => {
  const { select, teamId, luceneQuery, dateRange, limit, offset, orderBy } = options;

  // Collect rewrite result
  let tablesUsed = new Set<TableName>();
  let customFieldJoinCount = 0;
  let customFieldJoins = new Map<string, string>();
  let luceneWhere = '1=1';
  let luceneParams: unknown[] = [];

  // Get WHERE clause from Lucene query
  const query = luceneQuery?.trim() ?? '';
  if (query !== '' || dateRange != null) {
    const rewriteOptions = dateRange != null ? { dateRange } : {};
    const rewriteResult = rewriteLuceneQuery(
      query,
      options.target ?? SqlTarget.Postgres,
      rewriteOptions,
    );
    luceneWhere = rewriteResult.where;
    luceneParams = rewriteResult.params;
    tablesUsed = rewriteResult.tables;
    customFieldJoinCount = rewriteResult.customFieldJoinCount;
    customFieldJoins = rewriteResult.customFieldJoins;
  }

  // Build params array: JOIN params first, then WHERE params
  // This way JOIN uses $1, $2, etc. and WHERE uses subsequent indices
  const params: unknown[] = [];

  // Add custom field JOIN params first (field_name values)
  for (let i = 0; i < customFieldJoinCount; i++) {
    const alias = `cf${i}`;
    const fieldName = customFieldJoins.get(alias);
    if (fieldName != null) {
      params.push(fieldName);
    }
  }

  // Calculate offset for WHERE clause params
  const whereParamOffset = params.length;

  // Adjust Lucene WHERE clause param indices
  // The rewriter uses $1, $2, etc. - we need to offset them
  let adjustedLuceneWhere = luceneWhere;
  if (whereParamOffset > 0 && luceneWhere !== '1=1') {
    // Replace $N with $(N + offset) for all param references
    adjustedLuceneWhere = luceneWhere.replace(/\$(\d+)/g, (_, num) => {
      return `$${parseInt(num, 10) + whereParamOffset}`;
    });
  }

  // Add WHERE params
  params.push(...luceneParams);

  // Build WHERE conditions
  const conditions: string[] = [];

  // Add Lucene/date conditions
  if (adjustedLuceneWhere !== '1=1') {
    conditions.push(adjustedLuceneWhere);
  }

  // Add team scoping
  params.push(teamId);
  conditions.push(`c.team_id = $${params.length}::uuid`);

  const whereClause = conditions.length > 0 ? conditions.join(' AND ') : '1=1';

  // Build SELECT
  const selectClause = getSelectClause(select);

  // Build FROM with conditional JOINs
  let fromClause = 'FROM conversations c';
  if (needsAnalysesJoin(select, tablesUsed, orderBy?.column ?? null)) {
    fromClause += '\nLEFT JOIN analyses a ON a.conversation_id = c.id';
  }

  // Add custom field JOINs with field_name filter to prevent row duplication
  // Without field_name in JOIN, OR queries with regular fields cause N rows per conversation
  let joinParamIndex = 1; // Params are 1-indexed
  for (let i = 0; i < customFieldJoinCount; i++) {
    const alias = `cf${i}`;
    const fieldName = customFieldJoins.get(alias);
    if (fieldName != null) {
      fromClause += `\nLEFT JOIN custom_fields ${alias} ON ${alias}.conversation_id = c.id AND ${alias}.field_name = $${joinParamIndex}`;
      joinParamIndex++;
    } else {
      // Fallback for safety, though this shouldn't happen
      fromClause += `\nLEFT JOIN custom_fields ${alias} ON ${alias}.conversation_id = c.id`;
    }
  }

  // Build ORDER BY
  let orderByClause = '';
  if (select !== 'count' && orderBy != null) {
    // Validate column against whitelist to prevent SQL injection
    if (!VALID_ORDER_COLUMNS.has(orderBy.column)) {
      throw new Error(`Invalid ORDER BY column: '${orderBy.column}'`);
    }
    // Runtime validation for direction (defense in depth - TypeScript enforces at compile time)
    if (orderBy.direction !== 'ASC' && orderBy.direction !== 'DESC') {
      throw new Error(`Invalid ORDER BY direction: '${orderBy.direction}'`);
    }
    orderByClause = `\nORDER BY ${orderBy.column} ${orderBy.direction}`;
  } else if (select !== 'count') {
    // Default ordering
    orderByClause = '\nORDER BY c.created_at DESC';
  }

  // Build LIMIT/OFFSET
  let limitClause = '';
  if (select !== 'count') {
    if (limit != null) {
      params.push(limit);
      limitClause += `\nLIMIT $${params.length}`;
    }
    if (offset != null) {
      params.push(offset);
      limitClause += `\nOFFSET $${params.length}`;
    }
  }

  // Assemble full query
  const sql = `SELECT ${selectClause}\n${fromClause}\nWHERE ${whereClause}${orderByClause}${limitClause}`;

  return { sql, params };
};
