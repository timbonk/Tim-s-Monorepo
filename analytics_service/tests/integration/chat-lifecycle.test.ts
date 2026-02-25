import './guard.js';
import { afterAll, afterEach, beforeAll, describe, expect, it } from 'vitest';
import pg from 'pg';

const BASE_URL = process.env['ANALYTICS_URL'] ?? 'http://localhost:4000';
const TEST_ORG_ID = 'bbb00000-0000-0000-0000-000000000002';
const TEAM_ID = '99990000-1111-2222-3333-444455556666';

const AGENT_ID = 'a1b2c3d4-e5f6-7890-abcd-ef1234567890';
const AGENT_TEMPLATE_ID = 'f0e1d2c3-b4a5-6789-0abc-def123456789';
const AGENT_NAME = 'Chat Support Agent';
const AGENT_VERSION = 23;

let testPool: pg.Pool;
let testConversationIds: string[] = [];

beforeAll(async () => {
  testPool = new pg.Pool({
    host: process.env['TEST_PG_HOST'] ?? 'localhost',
    port: Number(process.env['TEST_PG_PORT'] ?? 5432),
    user: process.env['TEST_PG_USER'] ?? 'postgres',
    password: process.env['TEST_PG_PASSWORD'] ?? 'postgres',
    database: process.env['TEST_PG_DATABASE'] ?? 'analytics',
  });
  await testPool.query('SELECT 1');
});

afterAll(async () => {
  await testPool.end();
});

afterEach(async () => {
  for (const convId of testConversationIds) {
    await testPool.query('DELETE FROM conversations WHERE conversation_id = $1 AND org_id = $2', [
      convId,
      TEST_ORG_ID,
    ]);
  }
  testConversationIds = [];
});

const makeConvId = () => `chat-test-${crypto.randomUUID()}`;

const post = async (path: string, body: unknown, conversationId: string, orgId?: string) => {
  const url = `${BASE_URL}${path}?conversation_id=${encodeURIComponent(conversationId)}&org_id=${encodeURIComponent(orgId ?? TEST_ORG_ID)}`;
  return fetch(url, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      Authorization: 'Bearer test-token',
      'X-Team-Id': orgId ?? TEST_ORG_ID,
    },
    body: JSON.stringify(body),
  });
};

const patch = async (path: string, body: unknown, conversationId: string, orgId?: string) => {
  const url = `${BASE_URL}${path}?conversation_id=${encodeURIComponent(conversationId)}&org_id=${encodeURIComponent(orgId ?? TEST_ORG_ID)}`;
  return fetch(url, {
    method: 'PATCH',
    headers: {
      'Content-Type': 'application/json',
      Authorization: 'Bearer test-token',
      'X-Team-Id': orgId ?? TEST_ORG_ID,
    },
    body: JSON.stringify(body),
  });
};

const resolveUuid = async (conversationId: string): Promise<string | null> => {
  const result = await testPool.query<{ id: string }>(
    'SELECT id FROM conversations WHERE conversation_id = $1 AND org_id = $2',
    [conversationId, TEST_ORG_ID],
  );
  return result.rows[0]?.id ?? null;
};

const createBaseConversation = async (
  overrides: Record<string, unknown> = {},
  channel: number = 11,
): Promise<string> => {
  const convId = makeConvId();
  testConversationIds.push(convId);

  const body = {
    team_id: TEAM_ID,
    medium: 2,
    channel,
    status: 1,
    agent_id: AGENT_ID,
    agent_template_id: AGENT_TEMPLATE_ID,
    agent_name: AGENT_NAME,
    agent_version: AGENT_VERSION,
    created_at: '2024-01-25T10:00:00.000Z',
    ...overrides,
  };

  const resp = await post('/internal/v1/ticket-ingest/conversations', body, convId);
  expect(resp.status).toBe(200);
  return convId;
};

interface ConversationRow {
  id: string;
  conversation_id: string;
  org_id: string;
  team_id: string;
  medium: number;
  channel: number;
  status: number;
  agent_id: string;
  agent_template_id: string;
  agent_name: string;
  agent_version: number;
  environment: number;
  ticket_type: string | null;
  external_conversation_id: string | null;
  from_number: string | null;
  to_number: string | null;
  email_from: string | null;
  email_to: string[] | null;
  email_subject: string | null;
  finished_at: Date | null;
  call_duration_ms: number | null;
  error_details: string | null;
}

interface MessageRow {
  conversation_id: string;
  org_id: string;
  message_index: number;
  sent_at: Date;
  role: number;
  content: string | null;
  tool_call_id: string | null;
  speech_id: string | null;
  duration_ms: number | null;
  input_tokens: number | null;
  output_tokens: number | null;
}

interface CodeExecutionRow {
  conversation_id: string;
  org_id: string;
  call_index: number;
  executed_at: Date;
  tool_name: string;
  tool_type: number;
  status: number;
  duration_ms: number;
  input: Record<string, unknown> | null;
  output: Record<string, unknown> | null;
  error: string | null;
}

const getConversation = async (conversationId: string): Promise<ConversationRow | null> => {
  const result = await testPool.query<ConversationRow>(
    `SELECT * FROM conversations WHERE conversation_id = $1 AND org_id = $2`,
    [conversationId, TEST_ORG_ID],
  );
  return result.rows[0] ?? null;
};

const getMessages = async (conversationId: string): Promise<MessageRow[]> => {
  const uuid = await resolveUuid(conversationId);
  if (uuid == null) return [];
  const result = await testPool.query<MessageRow>(
    'SELECT * FROM messages WHERE conversation_id = $1 ORDER BY message_index',
    [uuid],
  );
  return result.rows;
};

const getCodeExecutions = async (conversationId: string): Promise<CodeExecutionRow[]> => {
  const uuid = await resolveUuid(conversationId);
  if (uuid == null) return [];
  const result = await testPool.query<CodeExecutionRow>(
    'SELECT * FROM code_executions WHERE conversation_id = $1 ORDER BY call_index',
    [uuid],
  );
  return result.rows;
};

describe('C1: WebSocket chat start (POST /internal/v1/ticket-ingest/conversations)', () => {
  it('creates a chat conversation with all NOT NULL fields via websocket channel', async () => {
    const convId = makeConvId();
    testConversationIds.push(convId);

    const resp = await post(
      '/internal/v1/ticket-ingest/conversations',
      {
        team_id: TEAM_ID,
        medium: 2,
        channel: 11,
        status: 1,
        agent_id: AGENT_ID,
        agent_template_id: AGENT_TEMPLATE_ID,
        agent_name: AGENT_NAME,
        agent_version: AGENT_VERSION,
        created_at: '2024-01-25T10:00:00.000Z',
        external_conversation_id: 'ws-session-abc',
        ticket_type: 'support',
        environment: 0,
      },
      convId,
    );

    expect(resp.status).toBe(200);

    const row = await getConversation(convId);
    expect(row).not.toBeNull();
    expect(row!.medium).toBe(2);
    expect(row!.channel).toBe(11);
    expect(row!.status).toBe(1);
    expect(row!.agent_id).toBe(AGENT_ID);
    expect(row!.agent_template_id).toBe(AGENT_TEMPLATE_ID);
    expect(row!.agent_name).toBe(AGENT_NAME);
    expect(row!.agent_version).toBe(AGENT_VERSION);
    expect(row!.team_id).toBe(TEAM_ID);
    expect(row!.org_id).toBe(TEST_ORG_ID);
    expect(row!.external_conversation_id).toBe('ws-session-abc');
    expect(row!.ticket_type).toBe('support');
    expect(row!.environment).toBe(0);
  });
});

describe('C2: REST/Email/WhatsApp/SMS session creation (POST /internal/v1/ticket-ingest/conversations)', () => {
  it('creates a REST channel chat', async () => {
    const convId = makeConvId();
    testConversationIds.push(convId);

    const resp = await post(
      '/internal/v1/ticket-ingest/conversations',
      {
        team_id: TEAM_ID,
        medium: 2,
        channel: 18,
        status: 1,
        agent_id: AGENT_ID,
        agent_template_id: AGENT_TEMPLATE_ID,
        agent_name: AGENT_NAME,
        agent_version: AGENT_VERSION,
        environment: 1,
        created_at: '2024-01-25T10:00:00.000Z',
      },
      convId,
    );

    expect(resp.status).toBe(200);
    const row = await getConversation(convId);
    expect(row).not.toBeNull();
    expect(row!.channel).toBe(18);
    expect(row!.medium).toBe(2);
  });

  it('creates a WhatsApp channel chat with phone numbers', async () => {
    const convId = makeConvId();
    testConversationIds.push(convId);

    const resp = await post(
      '/internal/v1/ticket-ingest/conversations',
      {
        team_id: TEAM_ID,
        medium: 2,
        channel: 13,
        status: 1,
        agent_id: AGENT_ID,
        agent_template_id: AGENT_TEMPLATE_ID,
        agent_name: AGENT_NAME,
        agent_version: AGENT_VERSION,
        environment: 1,
        from_number: '+5511999887766',
        to_number: '+15551234567',
        created_at: '2024-01-25T10:00:00.000Z',
      },
      convId,
    );

    expect(resp.status).toBe(200);
    const row = await getConversation(convId);
    expect(row).not.toBeNull();
    expect(row!.channel).toBe(13);
    expect(row!.from_number).toBe('+5511999887766');
    expect(row!.to_number).toBe('+15551234567');
  });

  it('creates an SMS channel chat', async () => {
    const convId = makeConvId();
    testConversationIds.push(convId);

    const resp = await post(
      '/internal/v1/ticket-ingest/conversations',
      {
        team_id: TEAM_ID,
        medium: 2,
        channel: 12,
        status: 1,
        agent_id: AGENT_ID,
        agent_template_id: AGENT_TEMPLATE_ID,
        agent_name: AGENT_NAME,
        agent_version: AGENT_VERSION,
        environment: 1,
        from_number: '+15559876543',
        to_number: '+15551234567',
        created_at: '2024-01-25T10:00:00.000Z',
      },
      convId,
    );

    expect(resp.status).toBe(200);
    const row = await getConversation(convId);
    expect(row).not.toBeNull();
    expect(row!.channel).toBe(12);
  });

  it('creates a Slack channel chat', async () => {
    const convId = makeConvId();
    testConversationIds.push(convId);

    const resp = await post(
      '/internal/v1/ticket-ingest/conversations',
      {
        team_id: TEAM_ID,
        medium: 2,
        channel: 14,
        status: 1,
        agent_id: AGENT_ID,
        agent_template_id: AGENT_TEMPLATE_ID,
        agent_name: AGENT_NAME,
        agent_version: AGENT_VERSION,
        environment: 0,
        created_at: '2024-01-25T10:00:00.000Z',
      },
      convId,
    );

    expect(resp.status).toBe(200);
    const row = await getConversation(convId);
    expect(row).not.toBeNull();
    expect(row!.channel).toBe(14);
  });

  it('creates an email session with email-specific fields', async () => {
    const convId = makeConvId();
    testConversationIds.push(convId);

    const resp = await post(
      '/internal/v1/ticket-ingest/conversations',
      {
        team_id: TEAM_ID,
        medium: 3,
        channel: 21,
        status: 1,
        agent_id: AGENT_ID,
        agent_template_id: AGENT_TEMPLATE_ID,
        agent_name: 'Email Support Bot',
        agent_version: 10,
        environment: 1,
        email_from: 'customer@example.com',
        email_to: ['support@company.com'],
        email_subject: 'Re: Order Inquiry #4567',
        created_at: '2024-01-25T10:00:00.000Z',
      },
      convId,
    );

    expect(resp.status).toBe(200);
    const row = await getConversation(convId);
    expect(row).not.toBeNull();
    expect(row!.medium).toBe(3);
    expect(row!.channel).toBe(21);
    expect(row!.email_from).toBe('customer@example.com');
    expect(row!.email_to).toEqual(['support@company.com']);
    expect(row!.email_subject).toBe('Re: Order Inquiry #4567');
    expect(row!.agent_name).toBe('Email Support Bot');
    expect(row!.agent_version).toBe(10);
  });

  it('creates a Teams channel chat', async () => {
    const convId = makeConvId();
    testConversationIds.push(convId);

    const resp = await post(
      '/internal/v1/ticket-ingest/conversations',
      {
        team_id: TEAM_ID,
        medium: 2,
        channel: 15,
        status: 1,
        agent_id: AGENT_ID,
        agent_template_id: AGENT_TEMPLATE_ID,
        agent_name: AGENT_NAME,
        agent_version: AGENT_VERSION,
        environment: 0,
        created_at: '2024-01-25T10:00:00.000Z',
      },
      convId,
    );

    expect(resp.status).toBe(200);
    const row = await getConversation(convId);
    expect(row).not.toBeNull();
    expect(row!.channel).toBe(15);
  });
});

describe('C3: Per-turn message upsert (POST /internal/v1/ticket-ingest/messages)', () => {
  it('inserts messages with all NOT NULL fields after first turn', async () => {
    const convId = await createBaseConversation();

    const resp = await post(
      '/internal/v1/ticket-ingest/messages',
      [
        {
          message_index: 0,
          role: 1,
          sent_at: '2024-01-25T10:00:00.000Z',
          content: 'Hi, I need help with my account',
        },
        {
          message_index: 1,
          role: 2,
          sent_at: '2024-01-25T10:00:01.000Z',
          content: 'Sure! What is the issue?',
        },
      ],
      convId,
    );

    expect(resp.status).toBe(200);
    const messages = await getMessages(convId);
    expect(messages).toHaveLength(2);
    expect(messages[0]!.message_index).toBe(0);
    expect(messages[0]!.role).toBe(1);
    expect(messages[0]!.sent_at).toBeInstanceOf(Date);
    expect(messages[0]!.content).toBe('Hi, I need help with my account');
    expect(messages[1]!.message_index).toBe(1);
    expect(messages[1]!.role).toBe(2);
  });

  it('upserts messages (appends new, preserves existing) on subsequent turns', async () => {
    const convId = await createBaseConversation();

    await post(
      '/internal/v1/ticket-ingest/messages',
      [
        { message_index: 0, role: 1, sent_at: '2024-01-25T10:00:00.000Z', content: 'Hello' },
        { message_index: 1, role: 2, sent_at: '2024-01-25T10:00:01.000Z', content: 'Hi!' },
      ],
      convId,
    );
    expect(await getMessages(convId)).toHaveLength(2);

    await post(
      '/internal/v1/ticket-ingest/messages',
      [
        { message_index: 0, role: 1, sent_at: '2024-01-25T10:00:00.000Z', content: 'Hello' },
        { message_index: 1, role: 2, sent_at: '2024-01-25T10:00:01.000Z', content: 'Hi!' },
        {
          message_index: 2,
          role: 1,
          sent_at: '2024-01-25T10:00:03.000Z',
          content: 'My order is late',
        },
        {
          message_index: 3,
          role: 2,
          sent_at: '2024-01-25T10:00:04.000Z',
          content: 'Let me look that up.',
        },
      ],
      convId,
    );

    const messages = await getMessages(convId);
    expect(messages).toHaveLength(4);
    expect(messages[2]!.content).toBe('My order is late');
    expect(messages[3]!.content).toBe('Let me look that up.');
  });
});

describe('C4: Per-turn code execution upsert (POST /internal/v1/ticket-ingest/code-executions)', () => {
  it('inserts code executions with all NOT NULL fields', async () => {
    const convId = await createBaseConversation();

    const resp = await post(
      '/internal/v1/ticket-ingest/code-executions',
      [
        {
          call_index: 0,
          executed_at: '2024-01-25T10:00:05.000Z',
          tool_name: 'lookup_account',
          tool_type: 2,
          status: 1,
          duration_ms: 150,
          output: { result: 'Found account' },
          logs: [{ level: 'info', msg: 'email matched' }],
        },
      ],
      convId,
    );

    expect(resp.status).toBe(200);
    const executions = await getCodeExecutions(convId);
    expect(executions).toHaveLength(1);
    expect(executions[0]!.call_index).toBe(0);
    expect(executions[0]!.executed_at).toBeInstanceOf(Date);
    expect(executions[0]!.tool_name).toBe('lookup_account');
    expect(executions[0]!.tool_type).toBe(2);
    expect(executions[0]!.status).toBe(1);
    expect(executions[0]!.duration_ms).toBe(150);
  });

  it('upserts code executions (appends new, updates existing) on subsequent turns', async () => {
    const convId = await createBaseConversation();

    await post(
      '/internal/v1/ticket-ingest/code-executions',
      [
        {
          call_index: 0,
          executed_at: '2024-01-25T10:00:01.000Z',
          tool_name: 'tool_a',
          tool_type: 1,
          status: 1,
          duration_ms: 10,
        },
        {
          call_index: 1,
          executed_at: '2024-01-25T10:00:02.000Z',
          tool_name: 'tool_b',
          tool_type: 2,
          status: 1,
          duration_ms: 20,
        },
      ],
      convId,
    );
    expect(await getCodeExecutions(convId)).toHaveLength(2);

    await post(
      '/internal/v1/ticket-ingest/code-executions',
      [
        {
          call_index: 0,
          executed_at: '2024-01-25T10:00:01.000Z',
          tool_name: 'tool_a',
          tool_type: 1,
          status: 1,
          duration_ms: 10,
        },
        {
          call_index: 1,
          executed_at: '2024-01-25T10:00:02.000Z',
          tool_name: 'tool_b',
          tool_type: 2,
          status: 1,
          duration_ms: 20,
        },
        {
          call_index: 2,
          executed_at: '2024-01-25T10:00:05.000Z',
          tool_name: 'tool_c',
          tool_type: 2,
          status: 1,
          duration_ms: 5,
        },
      ],
      convId,
    );

    const executions = await getCodeExecutions(convId);
    expect(executions).toHaveLength(3);
    expect(executions[0]!.tool_name).toBe('tool_a');
    expect(executions[1]!.tool_name).toBe('tool_b');
    expect(executions[2]!.tool_name).toBe('tool_c');
  });
});

describe('C5: End chat ingest (POST /internal/v1/ticket-ingest/conversations/ingest)', () => {
  it('atomically updates conversation + inserts messages + code executions on agent_ended', async () => {
    const convId = await createBaseConversation();

    const resp = await post(
      '/internal/v1/ticket-ingest/conversations/ingest',
      {
        conversation: {
          status: 4,
          finished_at: '2024-01-25T10:10:00.000Z',
          call_duration_ms: 5000,
        },
        messages: [
          {
            message_index: 0,
            role: 1,
            sent_at: '2024-01-25T10:00:00.000Z',
            content: 'I need to reset my password',
          },
          {
            message_index: 1,
            role: 2,
            sent_at: '2024-01-25T10:00:01.000Z',
            content: 'What is your email?',
          },
          {
            message_index: 2,
            role: 1,
            sent_at: '2024-01-25T10:00:03.000Z',
            content: 'john@example.com',
          },
          {
            message_index: 3,
            role: 2,
            sent_at: '2024-01-25T10:00:04.000Z',
            content: 'Password reset sent!',
          },
          {
            message_index: 4,
            role: 1,
            sent_at: '2024-01-25T10:00:05.000Z',
            content: 'Thanks!',
          },
          {
            message_index: 5,
            role: 2,
            sent_at: '2024-01-25T10:00:06.000Z',
            content: 'You are welcome!',
          },
        ],
        code_executions: [
          {
            call_index: 0,
            executed_at: '2024-01-25T10:00:04.000Z',
            tool_name: 'lookup_account',
            tool_type: 0,
            status: 1,
            duration_ms: 150,
            output: { result: 'Found account' },
          },
          {
            call_index: 1,
            executed_at: '2024-01-25T10:00:04.500Z',
            tool_name: 'send_reset_email',
            tool_type: 0,
            status: 1,
            duration_ms: 500,
            output: { result: 'Email sent' },
          },
        ],
      },
      convId,
    );

    expect(resp.status).toBe(200);

    const conv = await getConversation(convId);
    expect(conv).not.toBeNull();
    expect(conv!.status).toBe(4);
    expect(conv!.call_duration_ms).toBe(5000);
    expect(conv!.finished_at).toBeInstanceOf(Date);
    expect(conv!.agent_name).toBe(AGENT_NAME);

    const messages = await getMessages(convId);
    expect(messages).toHaveLength(6);
    expect(messages.map((m) => m.role)).toEqual([1, 2, 1, 2, 1, 2]);

    const executions = await getCodeExecutions(convId);
    expect(executions).toHaveLength(2);
    expect(executions[0]!.tool_name).toBe('lookup_account');
    expect(executions[0]!.tool_type).toBe(0);
    expect(executions[0]!.status).toBe(1);
    expect(executions[1]!.tool_name).toBe('send_reset_email');
  });

  it('end chat with user_ended status', async () => {
    const convId = await createBaseConversation();

    const resp = await post(
      '/internal/v1/ticket-ingest/conversations/ingest',
      {
        conversation: {
          status: 3,
          finished_at: '2024-01-25T10:05:00.000Z',
          call_duration_ms: 3000,
        },
        messages: [
          {
            message_index: 0,
            role: 1,
            sent_at: '2024-01-25T10:00:00.000Z',
            content: 'Bye',
          },
          {
            message_index: 1,
            role: 2,
            sent_at: '2024-01-25T10:00:01.000Z',
            content: 'Goodbye!',
          },
        ],
      },
      convId,
    );

    expect(resp.status).toBe(200);
    const conv = await getConversation(convId);
    expect(conv!.status).toBe(3);
  });

  it('end chat with failed status and error_details', async () => {
    const convId = await createBaseConversation();

    const resp = await post(
      '/internal/v1/ticket-ingest/conversations/ingest',
      {
        conversation: {
          status: 6,
          finished_at: '2024-01-25T10:01:00.000Z',
          call_duration_ms: 500,
          error_details: 'LLM timeout after 30s',
        },
        messages: [
          {
            message_index: 0,
            role: 1,
            sent_at: '2024-01-25T10:00:00.000Z',
            content: 'Hello?',
          },
        ],
      },
      convId,
    );

    expect(resp.status).toBe(200);
    const conv = await getConversation(convId);
    expect(conv!.status).toBe(6);
    expect(conv!.error_details).toBe('LLM timeout after 30s');
  });

  it('ingest replaces previously inserted per-turn messages and code executions', async () => {
    const convId = await createBaseConversation();

    await post(
      '/internal/v1/ticket-ingest/messages',
      [
        { message_index: 0, role: 1, sent_at: '2024-01-25T10:00:00.000Z', content: 'Hi' },
        { message_index: 1, role: 2, sent_at: '2024-01-25T10:00:01.000Z', content: 'Hello!' },
      ],
      convId,
    );
    await post(
      '/internal/v1/ticket-ingest/code-executions',
      [
        {
          call_index: 0,
          executed_at: '2024-01-25T10:00:01.000Z',
          tool_name: 'interim_tool',
          tool_type: 1,
          status: 1,
          duration_ms: 10,
        },
      ],
      convId,
    );

    const resp = await post(
      '/internal/v1/ticket-ingest/conversations/ingest',
      {
        conversation: {
          status: 4,
          finished_at: '2024-01-25T10:10:00.000Z',
          call_duration_ms: 6000,
        },
        messages: [
          { message_index: 0, role: 1, sent_at: '2024-01-25T10:00:00.000Z', content: 'Hi' },
          { message_index: 1, role: 2, sent_at: '2024-01-25T10:00:01.000Z', content: 'Hello!' },
          { message_index: 2, role: 1, sent_at: '2024-01-25T10:00:05.000Z', content: 'More' },
          { message_index: 3, role: 2, sent_at: '2024-01-25T10:00:06.000Z', content: 'Sure!' },
        ],
        code_executions: [
          {
            call_index: 0,
            executed_at: '2024-01-25T10:00:01.000Z',
            tool_name: 'final_tool',
            tool_type: 2,
            status: 1,
            duration_ms: 100,
          },
        ],
      },
      convId,
    );

    expect(resp.status).toBe(200);
    const messages = await getMessages(convId);
    expect(messages).toHaveLength(4);
    const executions = await getCodeExecutions(convId);
    expect(executions).toHaveLength(1);
    expect(executions[0]!.tool_name).toBe('final_tool');
  });
});

describe('C6: Transfer chat ingest (POST /internal/v1/ticket-ingest/conversations/ingest)', () => {
  it('transfers a chat to human agent via ingest', async () => {
    const convId = await createBaseConversation();

    const resp = await post(
      '/internal/v1/ticket-ingest/conversations/ingest',
      {
        conversation: {
          status: 5,
          finished_at: '2024-01-25T10:03:00.000Z',
          call_duration_ms: 2000,
        },
        messages: [
          {
            message_index: 0,
            role: 1,
            sent_at: '2024-01-25T10:00:00.000Z',
            content: 'I want to speak to a human',
          },
          {
            message_index: 1,
            role: 2,
            sent_at: '2024-01-25T10:00:01.000Z',
            content: 'Let me transfer you to a human agent.',
          },
        ],
      },
      convId,
    );

    expect(resp.status).toBe(200);
    const conv = await getConversation(convId);
    expect(conv).not.toBeNull();
    expect(conv!.status).toBe(5);
    expect(conv!.call_duration_ms).toBe(2000);
    expect(conv!.finished_at).toBeInstanceOf(Date);

    const messages = await getMessages(convId);
    expect(messages).toHaveLength(2);
    expect(messages[0]!.content).toBe('I want to speak to a human');
    expect(messages[1]!.content).toBe('Let me transfer you to a human agent.');
  });

  it('transfer with code executions', async () => {
    const convId = await createBaseConversation();

    const resp = await post(
      '/internal/v1/ticket-ingest/conversations/ingest',
      {
        conversation: {
          status: 5,
          finished_at: '2024-01-25T10:05:00.000Z',
          call_duration_ms: 3000,
        },
        messages: [
          {
            message_index: 0,
            role: 1,
            sent_at: '2024-01-25T10:00:00.000Z',
            content: 'This is too complicated',
          },
          {
            message_index: 1,
            role: 2,
            sent_at: '2024-01-25T10:00:01.000Z',
            content: 'I understand, let me look into this first.',
          },
          {
            message_index: 2,
            role: 2,
            sent_at: '2024-01-25T10:00:03.000Z',
            content: 'Transferring you now.',
          },
        ],
        code_executions: [
          {
            call_index: 0,
            executed_at: '2024-01-25T10:00:02.000Z',
            tool_name: 'check_eligibility',
            tool_type: 2,
            status: 1,
            duration_ms: 200,
          },
        ],
      },
      convId,
    );

    expect(resp.status).toBe(200);
    const conv = await getConversation(convId);
    expect(conv!.status).toBe(5);

    const messages = await getMessages(convId);
    expect(messages).toHaveLength(3);

    const executions = await getCodeExecutions(convId);
    expect(executions).toHaveLength(1);
    expect(executions[0]!.tool_name).toBe('check_eligibility');
  });

  it('transfer across different channel types (WhatsApp)', async () => {
    const convId = await createBaseConversation({}, 13);

    const resp = await post(
      '/internal/v1/ticket-ingest/conversations/ingest',
      {
        conversation: {
          status: 5,
          finished_at: '2024-01-25T10:02:00.000Z',
          call_duration_ms: 1500,
        },
        messages: [
          {
            message_index: 0,
            role: 1,
            sent_at: '2024-01-25T10:00:00.000Z',
            content: 'Please transfer me',
          },
          {
            message_index: 1,
            role: 2,
            sent_at: '2024-01-25T10:00:01.000Z',
            content: 'Transferring you now.',
          },
        ],
      },
      convId,
    );

    expect(resp.status).toBe(200);
    const conv = await getConversation(convId);
    expect(conv!.channel).toBe(13);
    expect(conv!.status).toBe(5);
  });
});

describe('Full chat lifecycle end-to-end', () => {
  it('simulates complete WebSocket chat: create -> messages -> code executions -> end', async () => {
    const convId = makeConvId();
    testConversationIds.push(convId);

    const createResp = await post(
      '/internal/v1/ticket-ingest/conversations',
      {
        team_id: TEAM_ID,
        medium: 2,
        channel: 11,
        status: 1,
        agent_id: AGENT_ID,
        agent_template_id: AGENT_TEMPLATE_ID,
        agent_name: AGENT_NAME,
        agent_version: AGENT_VERSION,
        environment: 0,
        created_at: '2024-01-25T10:00:00.000Z',
        external_conversation_id: 'ws-lifecycle-test',
        ticket_type: 'billing',
      },
      convId,
    );
    expect(createResp.status).toBe(200);

    const msg1Resp = await post(
      '/internal/v1/ticket-ingest/messages',
      [
        {
          message_index: 0,
          role: 1,
          sent_at: '2024-01-25T10:00:00.000Z',
          content: 'I have a billing question',
        },
        {
          message_index: 1,
          role: 2,
          sent_at: '2024-01-25T10:00:01.000Z',
          content: 'Sure, let me check your account.',
        },
      ],
      convId,
    );
    expect(msg1Resp.status).toBe(200);
    expect(await getMessages(convId)).toHaveLength(2);

    const exec1Resp = await post(
      '/internal/v1/ticket-ingest/code-executions',
      [
        {
          call_index: 0,
          executed_at: '2024-01-25T10:00:01.500Z',
          tool_name: 'get_billing_info',
          tool_type: 2,
          status: 1,
          duration_ms: 300,
          input: { args: '{"customer_id": "C-123"}' },
          output: { result: '{"balance": "$45.00"}' },
        },
      ],
      convId,
    );
    expect(exec1Resp.status).toBe(200);
    expect(await getCodeExecutions(convId)).toHaveLength(1);

    const msg2Resp = await post(
      '/internal/v1/ticket-ingest/messages',
      [
        {
          message_index: 0,
          role: 1,
          sent_at: '2024-01-25T10:00:00.000Z',
          content: 'I have a billing question',
        },
        {
          message_index: 1,
          role: 2,
          sent_at: '2024-01-25T10:00:01.000Z',
          content: 'Sure, let me check your account.',
        },
        {
          message_index: 2,
          role: 2,
          sent_at: '2024-01-25T10:00:02.000Z',
          content: 'Your current balance is $45.00.',
        },
        {
          message_index: 3,
          role: 1,
          sent_at: '2024-01-25T10:00:03.000Z',
          content: 'Can you apply a credit?',
        },
      ],
      convId,
    );
    expect(msg2Resp.status).toBe(200);
    expect(await getMessages(convId)).toHaveLength(4);

    const exec2Resp = await post(
      '/internal/v1/ticket-ingest/code-executions',
      [
        {
          call_index: 0,
          executed_at: '2024-01-25T10:00:01.500Z',
          tool_name: 'get_billing_info',
          tool_type: 2,
          status: 1,
          duration_ms: 300,
        },
        {
          call_index: 1,
          executed_at: '2024-01-25T10:00:03.500Z',
          tool_name: 'apply_credit',
          tool_type: 2,
          status: 1,
          duration_ms: 450,
        },
      ],
      convId,
    );
    expect(exec2Resp.status).toBe(200);
    expect(await getCodeExecutions(convId)).toHaveLength(2);

    const ingestResp = await post(
      '/internal/v1/ticket-ingest/conversations/ingest',
      {
        conversation: {
          status: 4,
          finished_at: '2024-01-25T10:10:00.000Z',
          call_duration_ms: 10000,
        },
        messages: [
          {
            message_index: 0,
            role: 1,
            sent_at: '2024-01-25T10:00:00.000Z',
            content: 'I have a billing question',
          },
          {
            message_index: 1,
            role: 2,
            sent_at: '2024-01-25T10:00:01.000Z',
            content: 'Sure, let me check your account.',
          },
          {
            message_index: 2,
            role: 2,
            sent_at: '2024-01-25T10:00:02.000Z',
            content: 'Your current balance is $45.00.',
          },
          {
            message_index: 3,
            role: 1,
            sent_at: '2024-01-25T10:00:03.000Z',
            content: 'Can you apply a credit?',
          },
          {
            message_index: 4,
            role: 2,
            sent_at: '2024-01-25T10:00:04.000Z',
            content: 'Done! $10 credit applied.',
          },
          {
            message_index: 5,
            role: 1,
            sent_at: '2024-01-25T10:00:05.000Z',
            content: 'Great, thanks!',
          },
          {
            message_index: 6,
            role: 2,
            sent_at: '2024-01-25T10:00:06.000Z',
            content: 'You are welcome. Goodbye!',
          },
        ],
        code_executions: [
          {
            call_index: 0,
            executed_at: '2024-01-25T10:00:01.500Z',
            tool_name: 'get_billing_info',
            tool_type: 0,
            status: 1,
            duration_ms: 300,
          },
          {
            call_index: 1,
            executed_at: '2024-01-25T10:00:03.500Z',
            tool_name: 'apply_credit',
            tool_type: 0,
            status: 1,
            duration_ms: 450,
          },
        ],
      },
      convId,
    );
    expect(ingestResp.status).toBe(200);

    const conv = await getConversation(convId);
    expect(conv).not.toBeNull();
    expect(conv!.status).toBe(4);
    expect(conv!.call_duration_ms).toBe(10000);
    expect(conv!.agent_name).toBe(AGENT_NAME);
    expect(conv!.team_id).toBe(TEAM_ID);
    expect(conv!.medium).toBe(2);
    expect(conv!.channel).toBe(11);
    expect(conv!.ticket_type).toBe('billing');

    const finalMessages = await getMessages(convId);
    expect(finalMessages).toHaveLength(7);
    expect(finalMessages[0]!.role).toBe(1);
    expect(finalMessages[6]!.role).toBe(2);

    const finalExecs = await getCodeExecutions(convId);
    expect(finalExecs).toHaveLength(2);
    expect(finalExecs[0]!.tool_name).toBe('get_billing_info');
    expect(finalExecs[1]!.tool_name).toBe('apply_credit');
  });

  it('simulates complete REST chat ending in transfer', async () => {
    const convId = makeConvId();
    testConversationIds.push(convId);

    await post(
      '/internal/v1/ticket-ingest/conversations',
      {
        team_id: TEAM_ID,
        medium: 2,
        channel: 18,
        status: 1,
        agent_id: AGENT_ID,
        agent_template_id: AGENT_TEMPLATE_ID,
        agent_name: AGENT_NAME,
        agent_version: AGENT_VERSION,
        environment: 1,
        created_at: '2024-01-25T11:00:00.000Z',
      },
      convId,
    );

    await post(
      '/internal/v1/ticket-ingest/messages',
      [
        {
          message_index: 0,
          role: 1,
          sent_at: '2024-01-25T11:00:00.000Z',
          content: 'I need a refund',
        },
        {
          message_index: 1,
          role: 2,
          sent_at: '2024-01-25T11:00:01.000Z',
          content: 'I understand. Let me check if you qualify.',
        },
      ],
      convId,
    );

    const transferResp = await post(
      '/internal/v1/ticket-ingest/conversations/ingest',
      {
        conversation: {
          status: 5,
          finished_at: '2024-01-25T11:02:00.000Z',
          call_duration_ms: 2000,
        },
        messages: [
          {
            message_index: 0,
            role: 1,
            sent_at: '2024-01-25T11:00:00.000Z',
            content: 'I need a refund',
          },
          {
            message_index: 1,
            role: 2,
            sent_at: '2024-01-25T11:00:01.000Z',
            content: 'I understand. Let me check if you qualify.',
          },
          {
            message_index: 2,
            role: 2,
            sent_at: '2024-01-25T11:00:02.000Z',
            content: 'Transferring you to our refunds team.',
          },
        ],
        code_executions: [
          {
            call_index: 0,
            executed_at: '2024-01-25T11:00:01.500Z',
            tool_name: 'check_refund_eligibility',
            tool_type: 0,
            status: 1,
            duration_ms: 200,
          },
        ],
      },
      convId,
    );

    expect(transferResp.status).toBe(200);
    const conv = await getConversation(convId);
    expect(conv!.status).toBe(5);
    expect(conv!.channel).toBe(18);
    expect(conv!.finished_at).toBeInstanceOf(Date);

    const messages = await getMessages(convId);
    expect(messages).toHaveLength(3);

    const executions = await getCodeExecutions(convId);
    expect(executions).toHaveLength(1);
    expect(executions[0]!.tool_name).toBe('check_refund_eligibility');
  });
});

describe('PATCH /internal/v1/ticket-ingest/conversations (partial update)', () => {
  it('updates conversation fields without overwriting unset fields', async () => {
    const convId = await createBaseConversation({
      ticket_type: 'support',
      external_conversation_id: 'ws-original',
    });

    const resp = await patch(
      '/internal/v1/ticket-ingest/conversations',
      { external_conversation_id: 'ws-updated', language_code: 'en-US' },
      convId,
    );

    expect(resp.status).toBe(200);
    const conv = await getConversation(convId);
    expect(conv!.external_conversation_id).toBe('ws-updated');
    expect(conv!.ticket_type).toBe('support');
    expect(conv!.agent_name).toBe(AGENT_NAME);
  });
});
