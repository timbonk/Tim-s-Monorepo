/**
 * Conversations DAL — execution layer for conversation CRUD.
 *
 * IMPORTANT: The `conversations` table has TWO ID columns:
 * - `id` (UUID, auto-generated via uuidv7()) — used as FK target by child tables
 * - `conversation_id` (TEXT) — the external identifier (call_id, chat ticket_id, etc.)
 *
 * All child tables (analyses, messages, code_executions) FK to `conversations.id` (UUID).
 * The Python client only knows `conversation_id` (TEXT) + `org_id`, so child table DAL
 * functions must first resolve the UUID via `resolveConversationUuid()`.
 */
import * as PostgresClient from 'src/clients/postgres/index.js';
import type * as dalPsql from 'src/dal/psql/index.js';
import { buildInsert, buildUpdate } from '../shared/query-writer.js';
import type { ConversationCreateIface, ConversationUpdateIface } from './types.js';

const WRITABLE_COLUMNS = [
  'team_id',
  'medium',
  'channel',
  'status',
  'agent_id',
  'agent_template_id',
  'agent_name',
  'agent_version',
  'environment',
  'experiment_id',
  'external_conversation_id',
  'created_at',
  'finished_at',
  'ticket_type',
  'billing_sku',
  'error_details',
  'initialization_values',
  'from_number',
  'to_number',
  'email_from',
  'email_to',
  'is_outbound',
  'language_code',
  'call_duration_ms',
  'call_user_speaking_time_ms',
  'call_agent_speaking_time_ms',
  'call_recording_url',
  'call_time_to_first_ai_turn_ms',
  'call_time_to_answer_ms',
  'transfer_to',
  'parent_conversation_id',
  'linked_conversation_ids',
  'email_subject',
  'email_group',
  'email_labels',
] as const;

/** INSERT a new conversation. Throws on duplicate (conversation_id, org_id). */
export const createConversation = async (
  conversationId: string,
  orgId: string,
  fields: ConversationCreateIface,
): Promise<dalPsql.Analytics.ConversationIface> => {
  const { sql, values } = buildInsert({
    table: 'conversations',
    writableColumns: WRITABLE_COLUMNS,
    fields,
    fixedColumns: { conversation_id: conversationId, org_id: orgId },
  });

  const result = await PostgresClient.Analytics.query<dalPsql.Analytics.ConversationIface>(
    sql,
    values,
  );
  return result.rows[0]!;
};

/** UPDATE an existing conversation by conversation_id + org_id. Returns null if not found. */
export const updateConversation = async (
  conversationId: string,
  orgId: string,
  fields: ConversationUpdateIface,
): Promise<dalPsql.Analytics.ConversationIface | null> => {
  const query = buildUpdate({
    table: 'conversations',
    writableColumns: WRITABLE_COLUMNS,
    fields,
    where: [
      { column: 'conversation_id', value: conversationId },
      { column: 'org_id', value: orgId },
    ],
    alwaysSet: { updated_at: 'NOW()' },
  });

  if (query == null) return null;
  const result = await PostgresClient.Analytics.query<dalPsql.Analytics.ConversationIface>(
    query.sql,
    query.values,
  );
  return result.rows[0] ?? null;
};

/** UPDATE an existing conversation by pre-resolved UUID. Used by the ingest endpoint. */
export const updateConversationByUuid = async (
  uuid: string,
  fields: ConversationUpdateIface,
): Promise<dalPsql.Analytics.ConversationIface | null> => {
  const query = buildUpdate({
    table: 'conversations',
    writableColumns: WRITABLE_COLUMNS,
    fields,
    where: [{ column: 'id', value: uuid }],
    alwaysSet: { updated_at: 'NOW()' },
  });

  if (query == null) return null;
  const result = await PostgresClient.Analytics.query<dalPsql.Analytics.ConversationIface>(
    query.sql,
    query.values,
  );
  return result.rows[0] ?? null;
};

export const resolveConversationUuid = async (
  conversationId: string,
  orgId: string,
): Promise<string | null> => {
  const result = await PostgresClient.Analytics.query<{ id: string }>(
    'SELECT id FROM conversations WHERE conversation_id = $1 AND org_id = $2',
    [conversationId, orgId],
  );
  return result.rows[0]?.id ?? null;
};
