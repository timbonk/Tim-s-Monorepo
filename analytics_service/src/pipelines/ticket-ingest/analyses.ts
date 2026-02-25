import * as PostgresClient from 'src/clients/postgres/index.js';
import { resolveConversationUuid } from './conversations.js';
import { logger } from 'src/logger.js';
import type * as dalPsql from 'src/dal/psql/index.js';
import { buildInsert, buildUpdate } from '../shared/query-writer.js';
import type { AnalysisWriteIface } from './types.js';

const UPDATABLE_COLUMNS = [
  'intent',
  'disposition_reason',
  'repeat_session',
  'sentiment',
  'sentiment_reasoning',
  'resolution_status',
  'resolution_reasoning',
  'summary',
  'transfer_summary',
  'tags',
  'hallucination_severity',
  'hallucination_type',
  'hallucination_result',
  'hallucination_reasoning',
  'csat',
  'dwr',
] as const;

/** Returns null if the conversation does not exist in PG yet. */
export const upsertAnalysis = async (
  conversationId: string,
  orgId: string,
  fields: AnalysisWriteIface,
): Promise<dalPsql.Analytics.AnalysisIface | null> => {
  const uuid = await resolveConversationUuid(conversationId, orgId);
  if (uuid == null) {
    logger.warn({ conversationId, orgId }, 'Conversation not found in PG');
    return null;
  }

  return await upsertAnalysisWithUuid(uuid, orgId, fields);
};

/** Upsert with a pre-resolved conversation UUID (used by the atomic ingest endpoint). */
export const upsertAnalysisWithUuid = async (
  uuid: string,
  orgId: string,
  fields: AnalysisWriteIface,
): Promise<dalPsql.Analytics.AnalysisIface> => {
  // Try UPDATE first — if the row exists, this is the fast path
  const updateQuery = buildUpdate({
    table: 'analyses',
    writableColumns: UPDATABLE_COLUMNS,
    fields,
    where: [{ column: 'conversation_id', value: uuid }],
    alwaysSet: { updated_at: 'NOW()' },
  });

  if (updateQuery != null) {
    const updateResult = await PostgresClient.Analytics.query<dalPsql.Analytics.AnalysisIface>(
      updateQuery.sql,
      updateQuery.values,
    );
    if (updateResult.rows.length > 0) return updateResult.rows[0]!;
  }

  // Row doesn't exist yet — INSERT with ON CONFLICT fallback
  const fieldEntries = new Map(Object.entries(fields));
  const providedCols: string[] = [];
  for (const col of UPDATABLE_COLUMNS) {
    if (fieldEntries.get(col) !== undefined) {
      providedCols.push(col);
    }
  }

  const insertQuery = buildInsert({
    table: 'analyses',
    writableColumns: UPDATABLE_COLUMNS,
    fields,
    fixedColumns: { conversation_id: uuid, org_id: orgId },
    onConflict: {
      keys: ['conversation_id'],
      updateColumns: providedCols,
      alwaysSet: { updated_at: 'NOW()' },
    },
  });

  const result = await PostgresClient.Analytics.query<dalPsql.Analytics.AnalysisIface>(
    insertQuery.sql,
    insertQuery.values,
  );
  return result.rows[0]!;
};
