import * as PostgresClient from 'src/clients/postgres/index.js';
import { resolveConversationUuid } from './conversations.js';
import { logger } from 'src/logger.js';
import type * as dalPsql from 'src/dal/psql/index.js';
import { buildBatchInsert } from '../shared/query-writer.js';
import type { MessageCustomFieldWriteIface } from './types.js';

const MESSAGE_CUSTOM_FIELD_COLUMNS = [
  'conversation_id',
  'org_id',
  'message_index',
  'field_name',
  'string_val',
  'number_val',
  'boolean_val',
  'json_val',
] as const;

const MESSAGE_CUSTOM_FIELD_JSON_COLUMNS = new Set(['json_val']);

/** Returns null if the conversation does not exist in PG yet. */
export const upsertMessageCustomFields = async (
  conversationId: string,
  orgId: string,
  fields: MessageCustomFieldWriteIface[],
): Promise<dalPsql.Analytics.MessageCustomFieldIface[] | null> => {
  const uuid = await resolveConversationUuid(conversationId, orgId);
  if (uuid == null) {
    logger.warn({ conversationId, orgId }, 'Conversation not found in PG');
    return null;
  }

  return await upsertMessageCustomFieldsWithUuid(uuid, orgId, fields);
};

// Uses DELETE + INSERT inside a transaction because message custom fields are always sent as a
// complete array, so stale rows from a previously larger array must be removed.
export const upsertMessageCustomFieldsWithUuid = async (
  uuid: string,
  orgId: string,
  fields: MessageCustomFieldWriteIface[],
): Promise<dalPsql.Analytics.MessageCustomFieldIface[]> => {
  let rows: dalPsql.Analytics.MessageCustomFieldIface[] = [];
  await PostgresClient.Analytics.useTransaction(async (client) => {
    await client.query('DELETE FROM message_custom_fields WHERE conversation_id = $1', [uuid]);

    if (fields.length === 0) return;

    const { sql, values } = buildBatchInsert({
      table: 'message_custom_fields',
      columns: MESSAGE_CUSTOM_FIELD_COLUMNS,
      rows: fields,
      contextValues: { conversation_id: uuid, org_id: orgId },
      jsonColumns: MESSAGE_CUSTOM_FIELD_JSON_COLUMNS,
    });

    const result = await client.query<dalPsql.Analytics.MessageCustomFieldIface>(sql, values);
    rows = result.rows;
  });
  return rows;
};
