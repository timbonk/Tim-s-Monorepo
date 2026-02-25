import { parseLuceneQuery, LuceneSyntaxError } from 'src/clients/lucene/index.js';
import {
  SqlTarget,
  type RewriteOptionsIface,
  type RewriteResultIface,
  type TransformContextIface,
  type GeneratorIface,
  type TableName,
} from './types.js';
import { transformNode } from './transform.js';
import { encodeSpecialTokens } from './encode.js';
import { postgresGenerator } from './generators/postgres.js';
import { DATE_COLUMN, getImplicitFieldMapping } from './schema.js';

export { SqlTarget } from './types.js';
export type { RewriteOptionsIface, RewriteResultIface } from './types.js';

const getGenerator = (target: SqlTarget): GeneratorIface => {
  switch (target) {
    case SqlTarget.Postgres:
      return postgresGenerator;
    case SqlTarget.Clickhouse:
      // TODO: Implement ClickHouse generator
      throw new Error('ClickHouse target not yet implemented');
  }
};

export const rewriteLuceneQuery = (
  query: string,
  target: SqlTarget,
  options: RewriteOptionsIface = {},
): RewriteResultIface => {
  const gen = getGenerator(target);
  const { dateRange } = options;

  // Collect all WHERE conditions and params
  const conditions: string[] = [];
  const params: unknown[] = [];
  const tables = new Set<TableName>();
  let customFieldJoinCount = 0;
  let customFieldJoins = new Map<string, string>();

  // Parse and transform the Lucene query
  if (query.trim() !== '') {
    try {
      const encodedQuery = encodeSpecialTokens(query);
      const ast = parseLuceneQuery(encodedQuery);

      const ctx: TransformContextIface = {
        implicitColumn: getImplicitFieldMapping().column,
        isNegatedAndParenthesized: false,
        params,
        tables,
        customFieldJoinCount: 0,
        customFieldAliases: new Map(),
      };

      const luceneWhere = transformNode(ast, gen, ctx);
      if (luceneWhere !== '') {
        conditions.push(`(${luceneWhere})`);
      }
      // Capture the final count and alias mapping after transformation
      customFieldJoinCount = ctx.customFieldJoinCount;
      // Invert the map: fieldName -> alias becomes alias -> fieldName
      for (const [fieldName, alias] of Array.from(ctx.customFieldAliases)) {
        customFieldJoins.set(alias, fieldName);
      }
    } catch (err) {
      if (err instanceof LuceneSyntaxError) {
        throw new Error(`Invalid Lucene query: ${err.message}`);
      }
      throw err;
    }
  }

  // Add date range condition (references conversations table)
  if (dateRange != null) {
    tables.add('conversations');
    const dateCondition = gen.dateRange(DATE_COLUMN, dateRange.start, dateRange.end, params);
    conditions.push(dateCondition);
  }

  // Build final WHERE clause
  const where = conditions.length > 0 ? conditions.join(' AND ') : '1=1';

  return {
    where,
    params,
    tables,
    customFieldJoinCount,
    customFieldJoins,
  };
};
