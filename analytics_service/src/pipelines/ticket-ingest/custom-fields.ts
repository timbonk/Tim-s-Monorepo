import * as PostgresClient from 'src/clients/postgres/index.js';
import { resolveConversationUuid } from './conversations.js';
import { logger } from 'src/logger.js';
import type * as dalPsql from 'src/dal/psql/index.js';
import { buildBatchInsert } from '../shared/query-writer.js';
import type { CustomFieldWriteIface } from './types.js';

const CUSTOM_FIELD_COLUMNS = [
  'conversation_id',
  'org_id',
  'field_name',
  'string_val',
  'number_val',
  'boolean_val',
  'json_val',
] as const;

const CUSTOM_FIELD_JSON_COLUMNS = new Set(['json_val']);

/** Returns null if the conversation does not exist in PG yet. */
export const upsertCustomFields = async (
  conversationId: string,
  orgId: string,
  fields: CustomFieldWriteIface[],
): Promise<dalPsql.Analytics.CustomFieldIface[] | null> => {
  const uuid = await resolveConversationUuid(conversationId, orgId);
  if (uuid == null) {
    logger.warn({ conversationId, orgId }, 'Conversation not found in PG');
    return null;
  }

  return await upsertCustomFieldsWithUuid(uuid, orgId, fields);
};

// Uses DELETE + INSERT inside a transaction because custom fields are always sent as a complete
// array, so stale rows from a previously larger array must be removed.
export const upsertCustomFieldsWithUuid = async (
  uuid: string,
  orgId: string,
  fields: CustomFieldWriteIface[],
): Promise<dalPsql.Analytics.CustomFieldIface[]> => {
  let rows: dalPsql.Analytics.CustomFieldIface[] = [];
  await PostgresClient.Analytics.useTransaction(async (client) => {
    await client.query('DELETE FROM custom_fields WHERE conversation_id = $1', [uuid]);

    if (fields.length === 0) return;

    const { sql, values } = buildBatchInsert({
      table: 'custom_fields',
      columns: CUSTOM_FIELD_COLUMNS,
      rows: fields,
      contextValues: { conversation_id: uuid, org_id: orgId },
      jsonColumns: CUSTOM_FIELD_JSON_COLUMNS,
    });

    const result = await client.query<dalPsql.Analytics.CustomFieldIface>(sql, values);
    rows = result.rows;
  });
  return rows;
};
