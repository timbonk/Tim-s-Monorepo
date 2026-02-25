import type { Express, Request, Response } from 'express';

import * as TicketIngestPipeline from 'src/pipelines/ticket-ingest/index.js';
import { logger } from 'src/logger.js';

/** Extract and validate conversation_id + org_id from query params. */
const parseQueryParams = (
  req: Request,
  res: Response,
): { conversationId: string; orgId: string } | null => {
  const conversationId = req.query.conversation_id;
  const orgId = req.query.org_id;
  if (typeof conversationId !== 'string' || typeof orgId !== 'string') {
    res.status(400).json({ error: 'conversation_id and org_id query params are required' });
    return null;
  }
  return { conversationId, orgId };
};

export const conversations = (app: Express) => {
  // CREATE — INSERT new conversation, 409 if already exists
  app.post('/internal/v1/ticket-ingest/conversations', async (req, res) => {
    try {
      const params = parseQueryParams(req, res);
      if (params == null) return;

      const row = await TicketIngestPipeline.Conversations.createConversation(
        params.conversationId,
        params.orgId,
        req.body,
      );
      res.json({ data: row });
    } catch (err) {
      // PG unique violation = conversation already exists
      if (err != null && typeof err === 'object' && 'code' in err && err.code === '23505') {
        res.status(409).json({ error: 'Conversation already exists' });
        return;
      }
      logger.error({ err, body: req.body }, 'POST /internal/v1/ticket-ingest/conversations failed');
      const message = err instanceof Error ? err.message : String(err);
      res.status(500).json({ error: message });
    }
  });

  // UPDATE — update existing conversation, 404 if not found
  app.patch('/internal/v1/ticket-ingest/conversations', async (req, res) => {
    try {
      const params = parseQueryParams(req, res);
      if (params == null) return;

      const row = await TicketIngestPipeline.Conversations.updateConversation(
        params.conversationId,
        params.orgId,
        req.body,
      );

      if (row == null) {
        res.status(404).json({ error: 'Conversation not found' });
        return;
      }

      res.json({ data: row });
    } catch (err) {
      logger.error(
        { err, body: req.body },
        'PATCH /internal/v1/ticket-ingest/conversations failed',
      );
      const msg = err instanceof Error ? err.message : String(err);
      res.status(500).json({ error: msg });
    }
  });

  // UPSERT analysis
  app.post('/internal/v1/ticket-ingest/analyses', async (req, res) => {
    try {
      const params = parseQueryParams(req, res);
      if (params == null) return;

      const row = await TicketIngestPipeline.Analyses.upsertAnalysis(
        params.conversationId,
        params.orgId,
        req.body,
      );

      if (row == null) {
        res.status(404).json({ error: 'Conversation not found in PG' });
        return;
      }

      res.json({ data: row });
    } catch (err) {
      logger.error({ err, body: req.body }, 'POST /internal/v1/ticket-ingest/analyses failed');
      const msg = err instanceof Error ? err.message : String(err);
      res.status(500).json({ error: msg });
    }
  });

  // UPSERT messages — body is raw MessageWriteIface[]
  app.post('/internal/v1/ticket-ingest/messages', async (req, res) => {
    try {
      const params = parseQueryParams(req, res);
      if (params == null) return;

      if (!Array.isArray(req.body) || req.body.length === 0) {
        logger.warn(
          { body: req.body },
          'POST /internal/v1/ticket-ingest/messages rejected: body must be a non-empty array',
        );
        res.status(400).json({ error: 'Request body must be a non-empty array' });
        return;
      }
      const rows = await TicketIngestPipeline.Messages.upsertMessages(
        params.conversationId,
        params.orgId,
        req.body,
      );

      if (rows == null) {
        res.status(404).json({ error: 'Conversation not found in PG' });
        return;
      }

      res.json({ data: { messages_count: rows.length } });
    } catch (err) {
      logger.error({ err, body: req.body }, 'POST /internal/v1/ticket-ingest/messages failed');
      const msg = err instanceof Error ? err.message : String(err);
      res.status(500).json({ error: msg });
    }
  });

  // UPSERT code executions — body is raw CodeExecutionWriteIface[]
  app.post('/internal/v1/ticket-ingest/code-executions', async (req, res) => {
    try {
      const params = parseQueryParams(req, res);
      if (params == null) return;

      if (!Array.isArray(req.body) || req.body.length === 0) {
        logger.warn(
          { body: req.body },
          'POST /internal/v1/ticket-ingest/code-executions rejected: body must be a non-empty array',
        );
        res.status(400).json({ error: 'Request body must be a non-empty array' });
        return;
      }
      const rows = await TicketIngestPipeline.CodeExecutions.upsertCodeExecutions(
        params.conversationId,
        params.orgId,
        req.body,
      );

      if (rows == null) {
        res.status(404).json({ error: 'Conversation not found in PG' });
        return;
      }

      res.json({ data: { code_executions_count: rows.length } });
    } catch (err) {
      logger.error(
        { err, body: req.body },
        'POST /internal/v1/ticket-ingest/code-executions failed',
      );
      const msg = err instanceof Error ? err.message : String(err);
      res.status(500).json({ error: msg });
    }
  });

  // REPLACE custom fields — body is raw CustomFieldWriteIface[]
  // Empty array is valid here: it means "clear all custom fields"
  app.post('/internal/v1/ticket-ingest/custom-fields', async (req, res) => {
    try {
      const params = parseQueryParams(req, res);
      if (params == null) return;

      if (!Array.isArray(req.body)) {
        logger.warn(
          { body: req.body },
          'POST /internal/v1/ticket-ingest/custom-fields rejected: body must be an array',
        );
        res.status(400).json({ error: 'Request body must be an array' });
        return;
      }
      const rows = await TicketIngestPipeline.CustomFields.upsertCustomFields(
        params.conversationId,
        params.orgId,
        req.body,
      );

      if (rows == null) {
        res.status(404).json({ error: 'Conversation not found in PG' });
        return;
      }

      res.json({ data: { custom_fields_count: rows.length } });
    } catch (err) {
      logger.error({ err, body: req.body }, 'POST /internal/v1/ticket-ingest/custom-fields failed');
      const msg = err instanceof Error ? err.message : String(err);
      res.status(500).json({ error: msg });
    }
  });

  // REPLACE message custom fields — body is raw MessageCustomFieldWriteIface[]
  // Empty array is valid here: it means "clear all message custom fields"
  app.post('/internal/v1/ticket-ingest/message-custom-fields', async (req, res) => {
    try {
      const params = parseQueryParams(req, res);
      if (params == null) return;

      if (!Array.isArray(req.body)) {
        logger.warn(
          { body: req.body },
          'POST /internal/v1/ticket-ingest/message-custom-fields rejected: body must be an array',
        );
        res.status(400).json({ error: 'Request body must be an array' });
        return;
      }
      const rows = await TicketIngestPipeline.MessageCustomFields.upsertMessageCustomFields(
        params.conversationId,
        params.orgId,
        req.body,
      );

      if (rows == null) {
        res.status(404).json({ error: 'Conversation not found in PG' });
        return;
      }

      res.json({ data: { message_custom_fields_count: rows.length } });
    } catch (err) {
      logger.error(
        { err, body: req.body },
        'POST /internal/v1/ticket-ingest/message-custom-fields failed',
      );
      const msg = err instanceof Error ? err.message : String(err);
      res.status(500).json({ error: msg });
    }
  });

  // Batch ingest — UPDATE conversation (404 if missing) + upsert messages + upsert code_executions
  app.post('/internal/v1/ticket-ingest/conversations/ingest', async (req, res) => {
    try {
      const params = parseQueryParams(req, res);
      if (params == null) return;

      const uuid = await TicketIngestPipeline.Conversations.resolveConversationUuid(
        params.conversationId,
        params.orgId,
      );
      if (uuid == null) {
        res.status(404).json({ error: 'Conversation not found in PG' });
        return;
      }

      let conversationRow: Awaited<
        ReturnType<typeof TicketIngestPipeline.Conversations.updateConversationByUuid>
      > = null;
      let messagesCount = 0;
      let codeExecutionsCount = 0;

      if (req.body.conversation != null) {
        conversationRow = await TicketIngestPipeline.Conversations.updateConversationByUuid(
          uuid,
          req.body.conversation,
        );
      }

      if (req.body.messages != null && req.body.messages.length > 0) {
        const messageRows = await TicketIngestPipeline.Messages.upsertMessagesWithUuid(
          uuid,
          params.orgId,
          req.body.messages,
        );
        messagesCount = messageRows.length;
      }

      if (req.body.code_executions != null && req.body.code_executions.length > 0) {
        const execRows = await TicketIngestPipeline.CodeExecutions.upsertCodeExecutionsWithUuid(
          uuid,
          params.orgId,
          req.body.code_executions,
        );
        codeExecutionsCount = execRows.length;
      }

      res.json({
        data: {
          conversation: conversationRow,
          messages_count: messagesCount,
          code_executions_count: codeExecutionsCount,
        },
      });
    } catch (err) {
      logger.error(
        { err, body: req.body },
        'POST /internal/v1/ticket-ingest/conversations/ingest failed',
      );
      const msg = err instanceof Error ? err.message : String(err);
      res.status(500).json({ error: msg });
    }
  });
};
