import * as PostgresClient from 'src/clients/postgres/index.js';
import { resolveConversationUuid } from './conversations.js';
import { logger } from 'src/logger.js';
import type * as dalPsql from 'src/dal/psql/index.js';
import { buildBatchUpsert } from '../shared/query-writer.js';
import type { CodeExecutionWriteIface } from './types.js';

const CODE_EXECUTION_COLUMNS = [
  'conversation_id',
  'org_id',
  'call_index',
  'message_index',
  'executed_at',
  'tool_name',
  'tool_type',
  'status',
  'duration_ms',
  'input',
  'output',
  'error',
  'logs',
] as const;

const CODE_EXECUTION_JSON_COLUMNS = new Set(['input', 'output', 'logs']);

/** Returns null if the conversation does not exist in PG yet. */
export const upsertCodeExecutions = async (
  conversationId: string,
  orgId: string,
  codeExecutions: CodeExecutionWriteIface[],
): Promise<dalPsql.Analytics.CodeExecutionIface[] | null> => {
  if (codeExecutions.length === 0) return [];

  const uuid = await resolveConversationUuid(conversationId, orgId);
  if (uuid == null) {
    logger.warn({ conversationId, orgId }, 'Conversation not found in PG');
    return null;
  }

  return await upsertCodeExecutionsWithUuid(uuid, orgId, codeExecutions);
};

/** Upsert with a pre-resolved conversation UUID (used by the atomic ingest endpoint). */
export const upsertCodeExecutionsWithUuid = async (
  uuid: string,
  orgId: string,
  codeExecutions: CodeExecutionWriteIface[],
): Promise<dalPsql.Analytics.CodeExecutionIface[]> => {
  if (codeExecutions.length === 0) return [];

  const { sql, values } = buildBatchUpsert({
    table: 'code_executions',
    columns: CODE_EXECUTION_COLUMNS,
    conflictKeys: ['conversation_id', 'call_index'],
    rows: codeExecutions,
    contextValues: { conversation_id: uuid, org_id: orgId },
    jsonColumns: CODE_EXECUTION_JSON_COLUMNS,
  });

  const result = await PostgresClient.Analytics.query<dalPsql.Analytics.CodeExecutionIface>(
    sql,
    values,
  );
  return result.rows;
};
