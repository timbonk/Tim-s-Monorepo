import * as PostgresClient from 'src/clients/postgres/index.js';
import { resolveConversationUuid } from './conversations.js';
import { logger } from 'src/logger.js';
import type * as dalPsql from 'src/dal/psql/index.js';
import { buildBatchUpsert } from '../shared/query-writer.js';
import type { MessageWriteIface } from './types.js';

const MESSAGE_COLUMNS = [
  'conversation_id',
  'org_id',
  'message_index',
  'sent_at',
  'role',
  'content',
  'tool_calls',
  'tool_call_id',
  'speech_id',
  'duration_ms',
  'eou_delay_ms',
  'llm_ttft_ms',
  'tts_ttfb_ms',
  'e2e_latency_ms',
  'input_tokens',
  'output_tokens',
  'sources',
  'variable_store',
  'email_message_id',
  'cc',
  'bcc',
] as const;

const MESSAGE_JSON_COLUMNS = new Set(['tool_calls', 'sources', 'variable_store']);

/** Returns null if the conversation does not exist in PG yet. */
export const upsertMessages = async (
  conversationId: string,
  orgId: string,
  messages: MessageWriteIface[],
): Promise<dalPsql.Analytics.MessageIface[] | null> => {
  if (messages.length === 0) return [];

  const uuid = await resolveConversationUuid(conversationId, orgId);
  if (uuid == null) {
    logger.warn({ conversationId, orgId }, 'Conversation not found in PG');
    return null;
  }

  return await upsertMessagesWithUuid(uuid, orgId, messages);
};

/** Upsert with a pre-resolved conversation UUID (used by the atomic ingest endpoint). */
export const upsertMessagesWithUuid = async (
  uuid: string,
  orgId: string,
  messages: MessageWriteIface[],
): Promise<dalPsql.Analytics.MessageIface[]> => {
  if (messages.length === 0) return [];

  const { sql, values } = buildBatchUpsert({
    table: 'messages',
    columns: MESSAGE_COLUMNS,
    conflictKeys: ['conversation_id', 'message_index'],
    rows: messages,
    contextValues: { conversation_id: uuid, org_id: orgId },
    jsonColumns: MESSAGE_JSON_COLUMNS,
  });

  const result = await PostgresClient.Analytics.query<dalPsql.Analytics.MessageIface>(sql, values);
  return result.rows;
};
