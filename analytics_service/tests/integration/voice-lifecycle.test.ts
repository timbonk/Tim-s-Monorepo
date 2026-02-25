import './guard.js';
import { describe, it, expect, beforeAll, afterAll, afterEach } from 'vitest';
import pg from 'pg';

const BASE_URL = process.env['ANALYTICS_URL'] ?? 'http://localhost:4000';
const AUTH_TOKEN = process.env['ANALYTICS_TOKEN'] ?? 'test-token';

const testPool = new pg.Pool({
  host: process.env['TEST_PG_HOST'] ?? 'localhost',
  port: Number(process.env['TEST_PG_PORT'] ?? 5432),
  user: process.env['TEST_PG_USER'] ?? 'postgres',
  password: process.env['TEST_PG_PASSWORD'] ?? 'postgres',
  database: process.env['TEST_PG_DATABASE'] ?? 'analytics',
});

const ORG_ID = 'aaa00000-0000-0000-0000-a00ce0000001';
const TEAM_ID = '99990000-1111-2222-3333-444455556666';
const AGENT_ID = 'a1b2c3d4-e5f6-7890-abcd-ef1234567890';
const AGENT_TEMPLATE_ID = 'f0e1d2c3-b4a5-6789-0abc-def123456789';
const AGENT_NAME = 'Test Voice Agent';
const AGENT_VERSION = 23;

const createdConversationIds: string[] = [];

const uniqueConvId = () => {
  const id = `voice-test-${Date.now()}-${Math.random().toString(36).slice(2, 8)}`;
  createdConversationIds.push(id);
  return id;
};

const post = async (
  path: string,
  body: unknown,
  conversationId: string,
  orgId: string = ORG_ID,
) => {
  const url = `${BASE_URL}${path}?conversation_id=${encodeURIComponent(conversationId)}&org_id=${encodeURIComponent(orgId)}`;
  return fetch(url, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      Authorization: `Bearer ${AUTH_TOKEN}`,
      'X-Team-Id': orgId,
    },
    body: JSON.stringify(body),
  });
};

const patch = async (
  path: string,
  body: unknown,
  conversationId: string,
  orgId: string = ORG_ID,
) => {
  const url = `${BASE_URL}${path}?conversation_id=${encodeURIComponent(conversationId)}&org_id=${encodeURIComponent(orgId)}`;
  return fetch(url, {
    method: 'PATCH',
    headers: {
      'Content-Type': 'application/json',
      Authorization: `Bearer ${AUTH_TOKEN}`,
      'X-Team-Id': orgId,
    },
    body: JSON.stringify(body),
  });
};

const getConversation = async (conversationId: string, orgId: string = ORG_ID) => {
  const result = await testPool.query(
    `SELECT * FROM conversations WHERE conversation_id = $1 AND org_id = $2`,
    [conversationId, orgId],
  );
  return result.rows[0] ?? null;
};

const getMessages = async (conversationId: string, orgId: string = ORG_ID) => {
  const result = await testPool.query(
    `SELECT m.* FROM messages m
     JOIN conversations c ON m.conversation_id = c.id
     WHERE c.conversation_id = $1 AND c.org_id = $2
     ORDER BY m.message_index`,
    [conversationId, orgId],
  );
  return result.rows;
};

const getCodeExecutions = async (conversationId: string, orgId: string = ORG_ID) => {
  const result = await testPool.query(
    `SELECT ce.* FROM code_executions ce
     JOIN conversations c ON ce.conversation_id = c.id
     WHERE c.conversation_id = $1 AND c.org_id = $2
     ORDER BY ce.call_index`,
    [conversationId, orgId],
  );
  return result.rows;
};

beforeAll(async () => {
  await testPool.query('DELETE FROM conversations WHERE org_id = $1', [ORG_ID]);
});

afterEach(async () => {
  for (const id of createdConversationIds) {
    await testPool.query('DELETE FROM conversations WHERE conversation_id = $1 AND org_id = $2', [
      id,
      ORG_ID,
    ]);
  }
  createdConversationIds.length = 0;
});

afterAll(async () => {
  await testPool.end();
});

describe('V1: Outbound call creation (POST /internal/v1/ticket-ingest/conversations)', () => {
  it('creates a voice conversation with all NOT NULL fields populated', async () => {
    const convId = uniqueConvId();

    const resp = await post(
      '/internal/v1/ticket-ingest/conversations',
      {
        medium: 1,
        status: 1,
        channel: 1,
        agent_id: AGENT_ID,
        agent_template_id: AGENT_TEMPLATE_ID,
        agent_name: AGENT_NAME,
        agent_version: AGENT_VERSION,
        team_id: TEAM_ID,
        environment: 1,
        from_number: '+15551234567',
        to_number: '+15559876543',
        is_outbound: true,
        created_at: '2024-01-25T00:00:00.000Z',
        parent_conversation_id: 'parent-call-xyz',
        initialization_values: { customer_id: 'C-001', priority: 'high' },
      },
      convId,
    );

    expect(resp.status).toBe(200);

    const row = await getConversation(convId);
    expect(row).not.toBeNull();

    expect(row.conversation_id).toBe(convId);
    expect(row.org_id).toBe(ORG_ID);
    expect(row.team_id).toBe(TEAM_ID);
    expect(row.medium).toBe(1);
    expect(row.channel).toBe(1);
    expect(row.status).toBe(1);
    expect(row.agent_id).toBe(AGENT_ID);
    expect(row.agent_template_id).toBe(AGENT_TEMPLATE_ID);
    expect(row.agent_name).toBe(AGENT_NAME);
    expect(row.agent_version).toBe(AGENT_VERSION);

    expect(row.environment).toBe(1);
    expect(row.is_outbound).toBe(true);
    expect(row.from_number).toBe('+15551234567');
    expect(row.to_number).toBe('+15559876543');
    expect(row.parent_conversation_id).toBe('parent-call-xyz');
    expect(row.initialization_values).toEqual({ customer_id: 'C-001', priority: 'high' });

    expect(row.id).toBeDefined();
    expect(row.created_at).toBeDefined();
    expect(row.updated_at).toBeDefined();
  });
});

describe('V2a: Inbound call creation (POST /internal/v1/ticket-ingest/conversations)', () => {
  it('creates inbound voice conversation with all NOT NULL fields', async () => {
    const convId = uniqueConvId();

    const resp = await post(
      '/internal/v1/ticket-ingest/conversations',
      {
        medium: 1,
        status: 1,
        channel: 2,
        agent_id: AGENT_ID,
        agent_template_id: AGENT_TEMPLATE_ID,
        agent_name: AGENT_NAME,
        agent_version: AGENT_VERSION,
        team_id: TEAM_ID,
        environment: 0,
        experiment_id: 'exp-ab-test-001',
        external_conversation_id: 'ext-livekit-room-123',
        language_code: 'en-US',
        call_recording_url: 'https://recordings.example.com/rec-001.wav',
      },
      convId,
    );

    expect(resp.status).toBe(200);

    const row = await getConversation(convId);
    expect(row).not.toBeNull();

    expect(row.team_id).toBe(TEAM_ID);
    expect(row.medium).toBe(1);
    expect(row.channel).toBe(2);
    expect(row.status).toBe(1);
    expect(row.agent_id).toBe(AGENT_ID);
    expect(row.agent_template_id).toBe(AGENT_TEMPLATE_ID);
    expect(row.agent_name).toBe(AGENT_NAME);
    expect(row.agent_version).toBe(AGENT_VERSION);

    expect(row.experiment_id).toBe('exp-ab-test-001');
    expect(row.external_conversation_id).toBe('ext-livekit-room-123');
    expect(row.language_code).toBe('en-US');
    expect(row.call_recording_url).toBe('https://recordings.example.com/rec-001.wav');
  });

  it('creates inbound call with SIP channel', async () => {
    const convId = uniqueConvId();

    const resp = await post(
      '/internal/v1/ticket-ingest/conversations',
      {
        medium: 1,
        status: 1,
        channel: 3,
        agent_id: AGENT_ID,
        agent_template_id: AGENT_TEMPLATE_ID,
        agent_name: AGENT_NAME,
        agent_version: AGENT_VERSION,
        team_id: TEAM_ID,
      },
      convId,
    );

    expect(resp.status).toBe(200);
    const row = await getConversation(convId);
    expect(row.channel).toBe(3);
  });
});

describe('V2b: Reconnect update (PATCH /internal/v1/ticket-ingest/conversations)', () => {
  it('updates existing conversation fields without changing NOT NULL fields', async () => {
    const convId = uniqueConvId();

    await post(
      '/internal/v1/ticket-ingest/conversations',
      {
        medium: 1,
        status: 1,
        channel: 1,
        agent_id: AGENT_ID,
        agent_template_id: AGENT_TEMPLATE_ID,
        agent_name: AGENT_NAME,
        agent_version: AGENT_VERSION,
        team_id: TEAM_ID,
      },
      convId,
    );

    const resp = await patch(
      '/internal/v1/ticket-ingest/conversations',
      {
        language_code: 'en-US',
        call_recording_url: 'https://recordings.example.com/rec-002.wav',
        external_conversation_id: 'ext-livekit-room-456',
        experiment_id: 'exp-variant-b',
      },
      convId,
    );

    expect(resp.status).toBe(200);

    const row = await getConversation(convId);
    expect(row).not.toBeNull();

    expect(row.medium).toBe(1);
    expect(row.channel).toBe(1);
    expect(row.status).toBe(1);
    expect(row.agent_id).toBe(AGENT_ID);
    expect(row.agent_template_id).toBe(AGENT_TEMPLATE_ID);
    expect(row.agent_name).toBe(AGENT_NAME);
    expect(row.agent_version).toBe(AGENT_VERSION);
    expect(row.team_id).toBe(TEAM_ID);

    expect(row.language_code).toBe('en-US');
    expect(row.call_recording_url).toBe('https://recordings.example.com/rec-002.wav');
    expect(row.external_conversation_id).toBe('ext-livekit-room-456');
    expect(row.experiment_id).toBe('exp-variant-b');
  });
});

describe('V3: End call ingest (POST /internal/v1/ticket-ingest/conversations/ingest)', () => {
  it('updates conversation, inserts messages, and inserts code_executions atomically', async () => {
    const convId = uniqueConvId();

    const createResp = await post(
      '/internal/v1/ticket-ingest/conversations',
      {
        medium: 1,
        status: 1,
        channel: 1,
        agent_id: AGENT_ID,
        agent_template_id: AGENT_TEMPLATE_ID,
        agent_name: AGENT_NAME,
        agent_version: AGENT_VERSION,
        team_id: TEAM_ID,
        environment: 1,
      },
      convId,
    );
    expect(createResp.status).toBe(200);

    const ingestResp = await post(
      '/internal/v1/ticket-ingest/conversations/ingest',
      {
        conversation: {
          status: 3,
          finished_at: '2024-01-25T01:23:20.000Z',
          call_duration_ms: 5000,
          call_recording_url: 'https://recordings.example.com/rec-001-redacted.wav',
        },
        messages: [
          {
            message_index: 0,
            role: 1,
            sent_at: '2024-01-25T00:00:00.000Z',
            content: 'Hi, I need help with my order',
          },
          {
            message_index: 1,
            role: 2,
            sent_at: '2024-01-25T00:00:01.000Z',
            content: 'Of course! What is your order number?',
            speech_id: 'sp-001',
            duration_ms: 1200,
            llm_ttft_ms: 95,
            tts_ttfb_ms: 65,
            e2e_latency_ms: 160,
          },
          {
            message_index: 2,
            role: 1,
            sent_at: '2024-01-25T00:00:03.000Z',
            content: 'ORD-12345',
          },
          {
            message_index: 3,
            role: 2,
            sent_at: '2024-01-25T00:00:04.000Z',
            content: 'Let me look that up.',
            speech_id: 'sp-002',
            input_tokens: 200,
            output_tokens: 15,
          },
          {
            message_index: 4,
            role: 4,
            sent_at: '2024-01-25T00:00:05.000Z',
            content: '{"status": "shipped", "eta": "2024-01-26"}',
            tool_call_id: 'tc-001',
          },
          {
            message_index: 5,
            role: 2,
            sent_at: '2024-01-25T00:00:06.000Z',
            content: 'Your order ORD-12345 has shipped and will arrive by January 26th.',
            speech_id: 'sp-003',
          },
          {
            message_index: 6,
            role: 1,
            sent_at: '2024-01-25T00:00:08.000Z',
            content: 'Great, thanks!',
          },
        ],
        code_executions: [
          {
            call_index: 0,
            executed_at: '2024-01-25T00:00:05.000Z',
            tool_name: 'lookup_order',
            tool_type: 2,
            status: 1,
            duration_ms: 255,
            input: { order_id: 'ORD-12345' },
            output: { status: 'shipped' },
            logs: [{ level: 'info', msg: 'queried orders API' }],
          },
        ],
      },
      convId,
    );

    expect(ingestResp.status).toBe(200);
    const body = JSON.parse(await ingestResp.text());
    expect(body.data.messages_count).toBe(7);
    expect(body.data.code_executions_count).toBe(1);

    const conv = await getConversation(convId);
    expect(conv.status).toBe(3);
    expect(conv.call_duration_ms).toBe(5000);
    expect(conv.call_recording_url).toBe('https://recordings.example.com/rec-001-redacted.wav');
    expect(conv.agent_name).toBe(AGENT_NAME);
    expect(conv.agent_id).toBe(AGENT_ID);
    expect(conv.medium).toBe(1);
    expect(conv.team_id).toBe(TEAM_ID);

    const messages = await getMessages(convId);
    expect(messages).toHaveLength(7);

    for (const msg of messages) {
      expect(msg.message_index).toBeTypeOf('number');
      expect(msg.role).toBeTypeOf('number');
      expect(msg.sent_at).toBeDefined();
      expect(msg.sent_at).not.toBeNull();
      expect(msg.org_id).toBe(ORG_ID);
      expect(msg.conversation_id).toBeDefined();
    }

    const roles = messages.map((m: Record<string, unknown>) => m.role);
    expect(roles).toEqual([1, 2, 1, 2, 4, 2, 1]);

    const assistantMsg = messages[1];
    expect(assistantMsg.speech_id).toBe('sp-001');
    expect(assistantMsg.duration_ms).toBe(1200);
    expect(assistantMsg.llm_ttft_ms).toBe(95);
    expect(assistantMsg.tts_ttfb_ms).toBe(65);
    expect(assistantMsg.e2e_latency_ms).toBe(160);

    const toolMsg = messages[4];
    expect(toolMsg.role).toBe(4);
    expect(toolMsg.tool_call_id).toBe('tc-001');

    const executions = await getCodeExecutions(convId);
    expect(executions).toHaveLength(1);

    const exec = executions[0];
    expect(exec.call_index).toBe(0);
    expect(exec.executed_at).toBeDefined();
    expect(exec.executed_at).not.toBeNull();
    expect(exec.tool_name).toBe('lookup_order');
    expect(exec.tool_type).toBe(2);
    expect(exec.status).toBe(1);
    expect(exec.duration_ms).toBe(255);
    expect(exec.org_id).toBe(ORG_ID);
  });

  it('upserts code_executions on re-ingest (ON CONFLICT DO UPDATE)', async () => {
    const convId = uniqueConvId();

    await post(
      '/internal/v1/ticket-ingest/conversations',
      {
        medium: 1,
        status: 1,
        channel: 1,
        agent_id: AGENT_ID,
        agent_template_id: AGENT_TEMPLATE_ID,
        agent_name: AGENT_NAME,
        agent_version: AGENT_VERSION,
        team_id: TEAM_ID,
      },
      convId,
    );

    await post(
      '/internal/v1/ticket-ingest/conversations/ingest',
      {
        conversation: { status: 3 },
        code_executions: [
          {
            call_index: 0,
            executed_at: '2024-01-25T00:00:01.000Z',
            tool_name: 'tool_a',
            tool_type: 1,
            status: 1,
            duration_ms: 10,
          },
          {
            call_index: 1,
            executed_at: '2024-01-25T00:00:02.000Z',
            tool_name: 'tool_b',
            tool_type: 2,
            status: 1,
            duration_ms: 20,
          },
        ],
      },
      convId,
    );

    let executions = await getCodeExecutions(convId);
    expect(executions).toHaveLength(2);

    await post(
      '/internal/v1/ticket-ingest/conversations/ingest',
      {
        conversation: { status: 3 },
        code_executions: [
          {
            call_index: 0,
            executed_at: '2024-01-25T00:00:01.000Z',
            tool_name: 'tool_a',
            tool_type: 1,
            status: 1,
            duration_ms: 10,
          },
          {
            call_index: 1,
            executed_at: '2024-01-25T00:00:02.000Z',
            tool_name: 'tool_b',
            tool_type: 2,
            status: 1,
            duration_ms: 20,
          },
          {
            call_index: 2,
            executed_at: '2024-01-25T00:00:05.000Z',
            tool_name: 'tool_c',
            tool_type: 1,
            status: 1,
            duration_ms: 5,
          },
        ],
      },
      convId,
    );

    executions = await getCodeExecutions(convId);
    expect(executions).toHaveLength(3);
    expect(executions[0].tool_name).toBe('tool_a');
    expect(executions[1].tool_name).toBe('tool_b');
    expect(executions[2].tool_name).toBe('tool_c');
  });

  it('upserts messages on re-ingest (ON CONFLICT DO UPDATE)', async () => {
    const convId = uniqueConvId();

    await post(
      '/internal/v1/ticket-ingest/conversations',
      {
        medium: 1,
        status: 1,
        channel: 1,
        agent_id: AGENT_ID,
        agent_template_id: AGENT_TEMPLATE_ID,
        agent_name: AGENT_NAME,
        agent_version: AGENT_VERSION,
        team_id: TEAM_ID,
      },
      convId,
    );

    await post(
      '/internal/v1/ticket-ingest/conversations/ingest',
      {
        conversation: { status: 1 },
        messages: [
          {
            message_index: 0,
            role: 1,
            sent_at: '2024-01-25T00:00:00.000Z',
            content: 'Hello',
          },
          {
            message_index: 1,
            role: 2,
            sent_at: '2024-01-25T00:00:01.000Z',
            content: 'Hi there!',
          },
        ],
      },
      convId,
    );

    let messages = await getMessages(convId);
    expect(messages).toHaveLength(2);

    await post(
      '/internal/v1/ticket-ingest/conversations/ingest',
      {
        conversation: { status: 3 },
        messages: [
          {
            message_index: 0,
            role: 1,
            sent_at: '2024-01-25T00:00:00.000Z',
            content: 'Hello',
          },
          {
            message_index: 1,
            role: 2,
            sent_at: '2024-01-25T00:00:01.000Z',
            content: 'Hi there! How can I help?',
          },
          {
            message_index: 2,
            role: 1,
            sent_at: '2024-01-25T00:00:02.000Z',
            content: 'Order check please',
          },
          {
            message_index: 3,
            role: 2,
            sent_at: '2024-01-25T00:00:03.000Z',
            content: 'Sure!',
          },
        ],
      },
      convId,
    );

    messages = await getMessages(convId);
    expect(messages).toHaveLength(4);
    expect(messages[1].content).toBe('Hi there! How can I help?');
  });
});

describe('Full voice lifecycle: V1 create -> V2b update -> V3 ingest', () => {
  it('executes the complete outbound call lifecycle', async () => {
    const convId = uniqueConvId();

    const createResp = await post(
      '/internal/v1/ticket-ingest/conversations',
      {
        medium: 1,
        status: 1,
        channel: 1,
        agent_id: AGENT_ID,
        agent_template_id: AGENT_TEMPLATE_ID,
        agent_name: AGENT_NAME,
        agent_version: AGENT_VERSION,
        team_id: TEAM_ID,
        environment: 1,
        from_number: '+15551234567',
        to_number: '+15559876543',
        is_outbound: true,
        created_at: '2024-01-25T00:00:00.000Z',
      },
      convId,
    );
    expect(createResp.status).toBe(200);

    const updateResp = await patch(
      '/internal/v1/ticket-ingest/conversations',
      {
        language_code: 'en-US',
        call_recording_url: 'https://recordings.example.com/rec-live.wav',
        external_conversation_id: 'livekit-room-789',
      },
      convId,
    );
    expect(updateResp.status).toBe(200);

    let conv = await getConversation(convId);
    expect(conv.agent_name).toBe(AGENT_NAME);
    expect(conv.medium).toBe(1);
    expect(conv.language_code).toBe('en-US');

    const ingestResp = await post(
      '/internal/v1/ticket-ingest/conversations/ingest',
      {
        conversation: {
          status: 3,
          finished_at: '2024-01-25T00:05:00.000Z',
          call_duration_ms: 300000,
          call_recording_url: 'https://recordings.example.com/rec-final.wav',
          call_user_speaking_time_ms: 120000,
          call_agent_speaking_time_ms: 150000,
          call_time_to_first_ai_turn_ms: 850,
          call_time_to_answer_ms: 2000,
        },
        messages: [
          {
            message_index: 0,
            role: 1,
            sent_at: '2024-01-25T00:00:00.000Z',
            content: 'Hello?',
          },
          {
            message_index: 1,
            role: 2,
            sent_at: '2024-01-25T00:00:01.000Z',
            content: 'Hi, this is support. How can I help?',
            speech_id: 'sp-001',
          },
          {
            message_index: 2,
            role: 1,
            sent_at: '2024-01-25T00:04:58.000Z',
            content: 'Thanks, goodbye!',
          },
        ],
        code_executions: [
          {
            call_index: 0,
            executed_at: '2024-01-25T00:02:00.000Z',
            tool_name: 'check_account',
            tool_type: 2,
            status: 1,
            duration_ms: 450,
            input: { account_id: 'ACC-123' },
            output: { status: 'active' },
          },
        ],
      },
      convId,
    );
    expect(ingestResp.status).toBe(200);

    conv = await getConversation(convId);
    expect(conv.status).toBe(3);
    expect(conv.call_duration_ms).toBe(300000);
    expect(conv.call_recording_url).toBe('https://recordings.example.com/rec-final.wav');
    expect(conv.call_user_speaking_time_ms).toBe(120000);
    expect(conv.call_agent_speaking_time_ms).toBe(150000);
    expect(conv.call_time_to_first_ai_turn_ms).toBe(850);
    expect(conv.call_time_to_answer_ms).toBe(2000);
    expect(conv.agent_name).toBe(AGENT_NAME);
    expect(conv.from_number).toBe('+15551234567');
    expect(conv.is_outbound).toBe(true);

    const messages = await getMessages(convId);
    expect(messages).toHaveLength(3);

    const executions = await getCodeExecutions(convId);
    expect(executions).toHaveLength(1);
    expect(executions[0].tool_name).toBe('check_account');
  });
});

describe('Full voice lifecycle: V2a create -> V2b reconnect -> V3 ingest', () => {
  it('executes the complete inbound call lifecycle', async () => {
    const convId = uniqueConvId();

    const createResp = await post(
      '/internal/v1/ticket-ingest/conversations',
      {
        medium: 1,
        status: 1,
        channel: 1,
        agent_id: AGENT_ID,
        agent_template_id: AGENT_TEMPLATE_ID,
        agent_name: AGENT_NAME,
        agent_version: AGENT_VERSION,
        team_id: TEAM_ID,
        environment: 0,
        from_number: '+15559876543',
        to_number: '+15551234567',
      },
      convId,
    );
    expect(createResp.status).toBe(200);

    const updateResp = await patch(
      '/internal/v1/ticket-ingest/conversations',
      {
        call_recording_url: 'https://recordings.example.com/inbound-rec.wav',
        language_code: 'es-MX',
        experiment_id: 'exp-spanish-v2',
      },
      convId,
    );
    expect(updateResp.status).toBe(200);

    const ingestResp = await post(
      '/internal/v1/ticket-ingest/conversations/ingest',
      {
        conversation: {
          status: 5,
          finished_at: '2024-01-25T00:10:00.000Z',
          call_duration_ms: 60000,
          transfer_to: 'human-agent-jane',
        },
        messages: [
          {
            message_index: 0,
            role: 1,
            sent_at: '2024-01-25T00:00:00.000Z',
            content: 'Necesito ayuda con mi cuenta',
          },
          {
            message_index: 1,
            role: 2,
            sent_at: '2024-01-25T00:00:02.000Z',
            content: 'Le transfiero a un agente.',
            speech_id: 'sp-transfer',
          },
        ],
      },
      convId,
    );
    expect(ingestResp.status).toBe(200);

    const conv = await getConversation(convId);
    expect(conv.status).toBe(5);
    expect(conv.transfer_to).toBe('human-agent-jane');
    expect(conv.language_code).toBe('es-MX');
    expect(conv.experiment_id).toBe('exp-spanish-v2');
  });
});

describe('Voice channel types round-trip correctly', () => {
  const voiceChannels = [
    { channel: 1, name: 'phone' },
    { channel: 2, name: 'web_voice' },
    { channel: 3, name: 'sip' },
  ];

  for (const { channel, name } of voiceChannels) {
    it(`creates voice conversation with channel=${channel} (${name})`, async () => {
      const convId = uniqueConvId();

      const resp = await post(
        '/internal/v1/ticket-ingest/conversations',
        {
          medium: 1,
          status: 1,
          channel,
          agent_id: AGENT_ID,
          agent_template_id: AGENT_TEMPLATE_ID,
          agent_name: AGENT_NAME,
          agent_version: AGENT_VERSION,
          team_id: TEAM_ID,
        },
        convId,
      );

      expect(resp.status).toBe(200);
      const row = await getConversation(convId);
      expect(row.channel).toBe(channel);
    });
  }
});
