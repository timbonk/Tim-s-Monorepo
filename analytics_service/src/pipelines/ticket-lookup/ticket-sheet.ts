import * as PostgresClient from 'src/clients/postgres/index.js';
import type * as dalPsql from 'src/dal/psql/index.js';

export interface TicketSheetIface extends dalPsql.Analytics.ConversationIface {
  analysis: dalPsql.Analytics.AnalysisIface | null;
  messages: dalPsql.Analytics.MessageIface[];
  custom_fields: dalPsql.Analytics.CustomFieldIface[];
}

export const getTicketSheet = async (
  teamId: string,
  conversationId: string,
): Promise<TicketSheetIface | null> => {
  const { rows } = await PostgresClient.Analytics.query<dalPsql.Analytics.ConversationIface>(
    `SELECT * FROM conversations WHERE conversation_id = $1 AND team_id = $2`,
    [conversationId, teamId],
  );

  const conversation = rows[0];
  if (conversation == null) return null;

  // Sub-tables FK to conversations.id (UUID), not conversations.conversation_id (text)
  const [analysisResult, messagesResult, customFieldsResult] = await Promise.all([
    PostgresClient.Analytics.query<dalPsql.Analytics.AnalysisIface>(
      `SELECT * FROM analyses WHERE conversation_id = $1 ORDER BY updated_at DESC LIMIT 1`,
      [conversation.id],
    ),
    PostgresClient.Analytics.query<dalPsql.Analytics.MessageIface>(
      `SELECT * FROM messages WHERE conversation_id = $1 ORDER BY message_index`,
      [conversation.id],
    ),
    PostgresClient.Analytics.query<dalPsql.Analytics.CustomFieldIface>(
      `SELECT * FROM custom_fields WHERE conversation_id = $1`,
      [conversation.id],
    ),
  ]);

  return {
    ...conversation,
    analysis: analysisResult.rows[0] ?? null,
    messages: messagesResult.rows,
    custom_fields: customFieldsResult.rows,
  };
};
