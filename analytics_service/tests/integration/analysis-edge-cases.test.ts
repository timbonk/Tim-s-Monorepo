import './guard.js';
import { describe, it, expect, afterEach, beforeAll, afterAll } from 'vitest';
import pg from 'pg';

const BASE_URL = process.env['ANALYTICS_URL'] ?? 'http://localhost:4000';
const AUTH_TOKEN = process.env['ANALYTICS_TOKEN'] ?? 'test-token';
const ORG_ID = 'eee00000-0000-0000-0000-000000000008';
const TEAM_ID = '99990000-1111-2222-3333-444455556666';
const AGENT_ID = 'a1b2c3d4-e5f6-7890-abcd-ef1234567890';
const AGENT_TEMPLATE_ID = 'f0e1d2c3-b4a5-6789-0abc-def123456789';
const AGENT_NAME = 'Edge Case Test Agent';
const AGENT_VERSION = 23;

let testPool: pg.Pool;
let testCounter = 0;
const createdConversationIds: string[] = [];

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

afterEach(async () => {
  for (const convId of createdConversationIds) {
    await testPool.query('DELETE FROM conversations WHERE conversation_id = $1 AND org_id = $2', [
      convId,
      ORG_ID,
    ]);
  }
  createdConversationIds.length = 0;
});

afterAll(async () => {
  await testPool.end();
});

const freshConversationId = (): string => {
  testCounter++;
  return `edge-test-${Date.now()}-${testCounter}`;
};

const track = (conversationId: string): string => {
  createdConversationIds.push(conversationId);
  return conversationId;
};

const post = async (
  path: string,
  body: unknown,
  conversationId: string,
  orgId: string = ORG_ID,
): Promise<Response> => {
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
): Promise<Response> => {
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

const createValidConversation = async (conversationId: string, orgId: string = ORG_ID) => {
  const resp = await post(
    '/internal/v1/ticket-ingest/conversations',
    {
      team_id: TEAM_ID,
      medium: 1,
      channel: 1,
      status: 1,
      agent_id: AGENT_ID,
      agent_template_id: AGENT_TEMPLATE_ID,
      agent_name: AGENT_NAME,
      agent_version: AGENT_VERSION,
    },
    conversationId,
    orgId,
  );
  expect(resp.status).toBe(200);
  return resp;
};

const resolveUuid = async (
  conversationId: string,
  orgId: string = ORG_ID,
): Promise<string | null> => {
  const result = await testPool.query<{ id: string }>(
    'SELECT id FROM conversations WHERE conversation_id = $1 AND org_id = $2',
    [conversationId, orgId],
  );
  return result.rows[0]?.id ?? null;
};

describe('Analysis lifecycle', () => {
  it('creates analysis on first upsert', async () => {
    const convId = track(freshConversationId());
    await createValidConversation(convId);

    const resp = await post(
      '/internal/v1/ticket-ingest/analyses',
      {
        summary: 'Customer asked about billing.',
        sentiment: 2,
        sentiment_reasoning: ['Customer was polite', 'Thanked the agent'],
        resolution_status: 1,
        resolution_reasoning: ['Issue was resolved'],
        tags: ['billing', 'resolved'],
        intent: 'billing_inquiry',
        csat: 4,
      },
      convId,
    );

    expect(resp.status).toBe(200);

    const uuid = await resolveUuid(convId);
    expect(uuid).not.toBeNull();

    const result = await testPool.query(
      'SELECT sentiment, sentiment_reasoning, resolution_status, resolution_reasoning, summary, intent, csat FROM analyses WHERE conversation_id = $1',
      [uuid],
    );
    expect(result.rows.length).toBe(1);
    const row = result.rows[0]!;
    expect(row.sentiment).toBe(2);
    expect(row.sentiment_reasoning).toEqual(['Customer was polite', 'Thanked the agent']);
    expect(row.resolution_status).toBe(1);
    expect(row.resolution_reasoning).toEqual(['Issue was resolved']);
    expect(row.summary).toBe('Customer asked about billing.');
    expect(row.intent).toBe('billing_inquiry');
    expect(row.csat).toBe(4);
  });

  it('updates existing analysis on second upsert', async () => {
    const convId = track(freshConversationId());
    await createValidConversation(convId);

    await post(
      '/internal/v1/ticket-ingest/analyses',
      {
        summary: 'Initial summary',
        sentiment: 3,
        sentiment_reasoning: [],
        resolution_status: 2,
        resolution_reasoning: [],
      },
      convId,
    );

    const resp = await post(
      '/internal/v1/ticket-ingest/analyses',
      {
        sentiment: 1,
        sentiment_reasoning: ['Very satisfied'],
      },
      convId,
    );
    expect(resp.status).toBe(200);

    const uuid = await resolveUuid(convId);
    const result = await testPool.query(
      'SELECT sentiment, sentiment_reasoning, resolution_status, summary FROM analyses WHERE conversation_id = $1',
      [uuid],
    );
    expect(result.rows.length).toBe(1);
    const row = result.rows[0]!;
    expect(row.sentiment).toBe(1);
    expect(row.sentiment_reasoning).toEqual(['Very satisfied']);
    expect(row.resolution_status).toBe(2);
    expect(row.summary).toBe('Initial summary');
  });

  it('re-upsert is idempotent (3 identical upserts produce 1 row)', async () => {
    const convId = track(freshConversationId());
    await createValidConversation(convId);

    const analysisBody = {
      summary: 'Idempotent test',
      sentiment: 3,
      sentiment_reasoning: ['neutral tone'],
      resolution_status: 3,
      resolution_reasoning: [],
    };

    for (let i = 0; i < 3; i++) {
      const resp = await post('/internal/v1/ticket-ingest/analyses', analysisBody, convId);
      expect(resp.status).toBe(200);
    }

    const uuid = await resolveUuid(convId);
    const result = await testPool.query(
      'SELECT count(*) as cnt FROM analyses WHERE conversation_id = $1',
      [uuid],
    );
    expect(Number(result.rows[0]!.cnt)).toBe(1);
  });

  it('partial analysis update preserves un-sent fields', async () => {
    const convId = track(freshConversationId());
    await createValidConversation(convId);

    await post(
      '/internal/v1/ticket-ingest/analyses',
      {
        summary: 'Full analysis',
        sentiment: 2,
        sentiment_reasoning: ['positive'],
        resolution_status: 1,
        resolution_reasoning: ['resolved'],
        intent: 'order_check',
        csat: 5,
        repeat_session: false,
        disposition_reason: 'inquiry_resolved',
      },
      convId,
    );

    const resp = await post(
      '/internal/v1/ticket-ingest/analyses',
      {
        tags: ['new_tag'],
      },
      convId,
    );
    expect(resp.status).toBe(200);

    const uuid = await resolveUuid(convId);
    const result = await testPool.query(
      'SELECT intent, sentiment, csat, repeat_session, disposition_reason, tags FROM analyses WHERE conversation_id = $1',
      [uuid],
    );
    const row = result.rows[0]!;
    expect(row.intent).toBe('order_check');
    expect(row.sentiment).toBe(2);
    expect(row.csat).toBe(5);
    expect(row.repeat_session).toBe(false);
    expect(row.disposition_reason).toBe('inquiry_resolved');
    expect(row.tags).toEqual(['new_tag']);
  });

  it('analysis for nonexistent conversation returns 404', async () => {
    const ghostId = freshConversationId();
    const resp = await post(
      '/internal/v1/ticket-ingest/analyses',
      {
        summary: 'ghost analysis',
        sentiment: 3,
        sentiment_reasoning: [],
        resolution_status: 3,
        resolution_reasoning: [],
      },
      ghostId,
    );
    expect(resp.status).toBe(404);
  });

  it('hallucination fields accept null (stored as NULL, not 0)', async () => {
    const convId = track(freshConversationId());
    await createValidConversation(convId);

    const resp = await post(
      '/internal/v1/ticket-ingest/analyses',
      {
        summary: 'Hallucination null test',
        sentiment: 3,
        sentiment_reasoning: [],
        resolution_status: 1,
        resolution_reasoning: [],
        hallucination_severity: null,
        hallucination_type: null,
        hallucination_result: null,
      },
      convId,
    );
    expect(resp.status).toBe(200);

    const uuid = await resolveUuid(convId);
    const result = await testPool.query(
      'SELECT hallucination_severity, hallucination_type, hallucination_result FROM analyses WHERE conversation_id = $1',
      [uuid],
    );
    const row = result.rows[0]!;
    expect(row.hallucination_severity).toBeNull();
    expect(row.hallucination_type).toBeNull();
    expect(row.hallucination_result).toBeNull();
  });

  it('hallucination fields accept valid enum values', async () => {
    const convId = track(freshConversationId());
    await createValidConversation(convId);

    const resp = await post(
      '/internal/v1/ticket-ingest/analyses',
      {
        summary: 'Hallucination value test',
        sentiment: 4,
        sentiment_reasoning: ['unhappy'],
        resolution_status: 2,
        resolution_reasoning: ['abandoned'],
        hallucination_severity: 2,
        hallucination_type: 1,
        hallucination_result: true,
        hallucination_reasoning: 'Agent made up a tracking number',
      },
      convId,
    );
    expect(resp.status).toBe(200);

    const uuid = await resolveUuid(convId);
    const result = await testPool.query(
      'SELECT hallucination_severity, hallucination_type, hallucination_result, hallucination_reasoning FROM analyses WHERE conversation_id = $1',
      [uuid],
    );
    const row = result.rows[0]!;
    expect(row.hallucination_severity).toBe(2);
    expect(row.hallucination_type).toBe(1);
    expect(row.hallucination_result).toBe(true);
    expect(row.hallucination_reasoning).toBe('Agent made up a tracking number');
  });

  it('DWR jsonb field round-trips correctly', async () => {
    const convId = track(freshConversationId());
    await createValidConversation(convId);

    const dwr = {
      result: 'yes',
      question_asked: true,
      capture_method: 'voice',
      feedback: 'Very helpful',
    };

    const resp = await post(
      '/internal/v1/ticket-ingest/analyses',
      {
        summary: 'DWR test',
        sentiment: 2,
        sentiment_reasoning: [],
        resolution_status: 1,
        resolution_reasoning: [],
        dwr,
      },
      convId,
    );
    expect(resp.status).toBe(200);

    const uuid = await resolveUuid(convId);
    const result = await testPool.query('SELECT dwr FROM analyses WHERE conversation_id = $1', [
      uuid,
    ]);
    expect(result.rows[0]!.dwr).toEqual(dwr);
  });
});

describe('Conversation CREATE — missing NOT NULL fields', () => {
  const requiredFields = {
    team_id: TEAM_ID,
    medium: 1,
    channel: 1,
    status: 1,
    agent_id: AGENT_ID,
    agent_template_id: AGENT_TEMPLATE_ID,
    agent_name: AGENT_NAME,
  };

  const fieldNames = Object.keys(requiredFields) as Array<keyof typeof requiredFields>;

  for (const fieldToOmit of fieldNames) {
    it(`rejects CREATE when ${fieldToOmit} is missing`, async () => {
      const convId = track(freshConversationId());

      const body = { ...requiredFields };
      delete body[fieldToOmit];

      const resp = await post('/internal/v1/ticket-ingest/conversations', body, convId);
      expect(resp.status).toBeGreaterThanOrEqual(400);

      const result = await testPool.query(
        'SELECT count(*) as cnt FROM conversations WHERE conversation_id = $1 AND org_id = $2',
        [convId, ORG_ID],
      );
      expect(Number(result.rows[0]!.cnt)).toBe(0);
    });
  }
});

describe('Duplicate conversation CREATE', () => {
  it('returns 409 on duplicate CREATE', async () => {
    const convId = track(freshConversationId());

    const body = {
      team_id: TEAM_ID,
      medium: 1,
      channel: 1,
      status: 1,
      agent_id: AGENT_ID,
      agent_template_id: AGENT_TEMPLATE_ID,
      agent_name: AGENT_NAME,
      agent_version: AGENT_VERSION,
    };

    const resp1 = await post('/internal/v1/ticket-ingest/conversations', body, convId);
    expect(resp1.status).toBe(200);

    const resp2 = await post('/internal/v1/ticket-ingest/conversations', body, convId);
    expect(resp2.status).toBe(409);

    const result = await testPool.query(
      'SELECT count(*) as cnt FROM conversations WHERE conversation_id = $1 AND org_id = $2',
      [convId, ORG_ID],
    );
    expect(Number(result.rows[0]!.cnt)).toBe(1);
  });
});

describe('Ingest for nonexistent conversation', () => {
  it('returns 404 for ingest on nonexistent conversation', async () => {
    const ghostId = freshConversationId();
    const resp = await post(
      '/internal/v1/ticket-ingest/conversations/ingest',
      {
        conversation: { status: 3, finished_at: new Date().toISOString(), call_duration_ms: 1000 },
        messages: [
          { message_index: 0, role: 1, sent_at: new Date().toISOString(), content: 'hello' },
        ],
      },
      ghostId,
    );
    expect(resp.status).toBe(404);
  });

  it('returns 404 for messages on nonexistent conversation', async () => {
    const ghostId = freshConversationId();
    const resp = await post(
      '/internal/v1/ticket-ingest/messages',
      [{ message_index: 0, role: 1, sent_at: new Date().toISOString(), content: 'hello' }],
      ghostId,
    );
    expect(resp.status).toBe(404);
  });

  it('returns 404 for code-executions on nonexistent conversation', async () => {
    const ghostId = freshConversationId();
    const resp = await post(
      '/internal/v1/ticket-ingest/code-executions',
      [
        {
          call_index: 0,
          executed_at: new Date().toISOString(),
          tool_name: 'test',
          tool_type: 0,
          status: 0,
          duration_ms: 10,
        },
      ],
      ghostId,
    );
    expect(resp.status).toBe(404);
  });
});

describe('Code executions with tool_type=0 and status=0', () => {
  it('round-trips tool_type=0 and status=0 correctly', async () => {
    const convId = track(freshConversationId());
    await createValidConversation(convId);

    const resp = await post(
      '/internal/v1/ticket-ingest/code-executions',
      [
        {
          call_index: 0,
          executed_at: '2024-01-25T10:00:00.000Z',
          tool_name: 'unknown_tool',
          tool_type: 0,
          status: 0,
          duration_ms: 100,
        },
      ],
      convId,
    );
    expect(resp.status).toBe(200);

    const uuid = await resolveUuid(convId);
    const result = await testPool.query(
      'SELECT call_index, tool_name, tool_type, status, duration_ms FROM code_executions WHERE conversation_id = $1',
      [uuid],
    );
    expect(result.rows.length).toBe(1);
    const row = result.rows[0]!;
    expect(row.call_index).toBe(0);
    expect(row.tool_name).toBe('unknown_tool');
    expect(row.tool_type).toBe(0);
    expect(row.status).toBe(0);
    expect(row.duration_ms).toBe(100);
  });
});

describe('Messages — all 5 role values', () => {
  it('stores all 5 role values correctly', async () => {
    const convId = track(freshConversationId());
    await createValidConversation(convId);

    const messages = [
      { message_index: 0, role: 1, sent_at: '2024-01-25T10:00:00Z', content: 'User message' },
      { message_index: 1, role: 2, sent_at: '2024-01-25T10:00:01Z', content: 'Assistant message' },
      { message_index: 2, role: 3, sent_at: '2024-01-25T10:00:02Z', content: 'System message' },
      {
        message_index: 3,
        role: 4,
        sent_at: '2024-01-25T10:00:03Z',
        content: '{"result": "data"}',
        tool_call_id: 'tc-001',
      },
      {
        message_index: 4,
        role: 5,
        sent_at: '2024-01-25T10:00:04Z',
        content: 'Human agent message',
      },
    ];

    const resp = await post('/internal/v1/ticket-ingest/messages', messages, convId);
    expect(resp.status).toBe(200);

    const uuid = await resolveUuid(convId);
    const result = await testPool.query(
      'SELECT message_index, role, content FROM messages WHERE conversation_id = $1 ORDER BY message_index',
      [uuid],
    );
    expect(result.rows.length).toBe(5);
    expect(result.rows.map((r) => r.role)).toEqual([1, 2, 3, 4, 5]);
    expect(result.rows[0]!.content).toBe('User message');
    expect(result.rows[3]!.content).toBe('{"result": "data"}');
    expect(result.rows[4]!.content).toBe('Human agent message');
  });
});

describe('Empty arrays in ingest', () => {
  it('ingest with empty messages and code_executions updates conversation only', async () => {
    const convId = track(freshConversationId());
    await createValidConversation(convId);

    const resp = await post(
      '/internal/v1/ticket-ingest/conversations/ingest',
      {
        conversation: { status: 3, finished_at: new Date().toISOString(), call_duration_ms: 500 },
        messages: [],
        code_executions: [],
      },
      convId,
    );
    expect(resp.status).toBe(200);

    const uuid = await resolveUuid(convId);

    const convResult = await testPool.query('SELECT status FROM conversations WHERE id = $1', [
      uuid,
    ]);
    expect(convResult.rows[0]!.status).toBe(3);

    const msgResult = await testPool.query(
      'SELECT count(*) as cnt FROM messages WHERE conversation_id = $1',
      [uuid],
    );
    expect(Number(msgResult.rows[0]!.cnt)).toBe(0);

    const execResult = await testPool.query(
      'SELECT count(*) as cnt FROM code_executions WHERE conversation_id = $1',
      [uuid],
    );
    expect(Number(execResult.rows[0]!.cnt)).toBe(0);
  });

  it('ingest with only conversation update (no messages/code_executions keys)', async () => {
    const convId = track(freshConversationId());
    await createValidConversation(convId);

    const resp = await post(
      '/internal/v1/ticket-ingest/conversations/ingest',
      {
        conversation: { status: 4, finished_at: new Date().toISOString(), call_duration_ms: 2000 },
      },
      convId,
    );
    expect(resp.status).toBe(200);

    const uuid = await resolveUuid(convId);
    const convResult = await testPool.query('SELECT status FROM conversations WHERE id = $1', [
      uuid,
    ]);
    expect(convResult.rows[0]!.status).toBe(4);
  });

  it('empty messages array via direct endpoint returns 400', async () => {
    const convId = track(freshConversationId());
    await createValidConversation(convId);

    const resp = await post('/internal/v1/ticket-ingest/messages', [], convId);
    expect(resp.status).toBe(400);
  });

  it('empty code-executions array via direct endpoint returns 400', async () => {
    const convId = track(freshConversationId());
    await createValidConversation(convId);

    const resp = await post('/internal/v1/ticket-ingest/code-executions', [], convId);
    expect(resp.status).toBe(400);
  });
});

describe('Additional edge cases', () => {
  it('missing query params (no conversation_id or org_id) returns 400', async () => {
    const resp = await fetch(`${BASE_URL}/internal/v1/ticket-ingest/conversations`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        Authorization: `Bearer ${AUTH_TOKEN}`,
        'X-Team-Id': ORG_ID,
      },
      body: JSON.stringify({
        team_id: TEAM_ID,
        medium: 1,
        channel: 1,
        status: 1,
        agent_id: AGENT_ID,
        agent_template_id: AGENT_TEMPLATE_ID,
        agent_name: AGENT_NAME,
        agent_version: AGENT_VERSION,
      }),
    });
    expect(resp.status).toBe(400);
  });

  it('missing conversation_id query param returns 400', async () => {
    const resp = await fetch(
      `${BASE_URL}/internal/v1/ticket-ingest/conversations?org_id=${ORG_ID}`,
      {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          Authorization: `Bearer ${AUTH_TOKEN}`,
          'X-Team-Id': ORG_ID,
        },
        body: JSON.stringify({
          team_id: TEAM_ID,
          medium: 1,
          channel: 1,
          status: 1,
          agent_id: AGENT_ID,
          agent_template_id: AGENT_TEMPLATE_ID,
          agent_name: AGENT_NAME,
          agent_version: AGENT_VERSION,
        }),
      },
    );
    expect(resp.status).toBe(400);
  });

  it('missing org_id query param returns 400', async () => {
    const id = freshConversationId();
    const resp = await fetch(
      `${BASE_URL}/internal/v1/ticket-ingest/conversations?conversation_id=${id}`,
      {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          Authorization: `Bearer ${AUTH_TOKEN}`,
          'X-Team-Id': ORG_ID,
        },
        body: JSON.stringify({
          team_id: TEAM_ID,
          medium: 1,
          channel: 1,
          status: 1,
          agent_id: AGENT_ID,
          agent_template_id: AGENT_TEMPLATE_ID,
          agent_name: AGENT_NAME,
          agent_version: AGENT_VERSION,
        }),
      },
    );
    expect(resp.status).toBe(400);
  });

  it('PATCH for nonexistent conversation returns 404', async () => {
    const ghostId = freshConversationId();
    const resp = await patch('/internal/v1/ticket-ingest/conversations', { status: 3 }, ghostId);
    expect(resp.status).toBe(404);
  });

  it('message upsert is idempotent', async () => {
    const convId = track(freshConversationId());
    await createValidConversation(convId);

    const messages = [
      { message_index: 0, role: 1, sent_at: '2024-01-25T10:00:00Z', content: 'Hello' },
      { message_index: 1, role: 2, sent_at: '2024-01-25T10:00:01Z', content: 'Hi there!' },
    ];

    await post('/internal/v1/ticket-ingest/messages', messages, convId);
    await post('/internal/v1/ticket-ingest/messages', messages, convId);

    const uuid = await resolveUuid(convId);
    const result = await testPool.query(
      'SELECT count(*) as cnt FROM messages WHERE conversation_id = $1',
      [uuid],
    );
    expect(Number(result.rows[0]!.cnt)).toBe(2);
  });

  it('message upsert appends new messages and updates existing ones', async () => {
    const convId = track(freshConversationId());
    await createValidConversation(convId);

    await post(
      '/internal/v1/ticket-ingest/messages',
      [
        { message_index: 0, role: 1, sent_at: '2024-01-25T10:00:00Z', content: 'Hello' },
        { message_index: 1, role: 2, sent_at: '2024-01-25T10:00:01Z', content: 'Hi!' },
      ],
      convId,
    );

    await post(
      '/internal/v1/ticket-ingest/messages',
      [
        { message_index: 0, role: 1, sent_at: '2024-01-25T10:00:00Z', content: 'Hello' },
        { message_index: 1, role: 2, sent_at: '2024-01-25T10:00:01Z', content: 'Hi!' },
        { message_index: 2, role: 1, sent_at: '2024-01-25T10:00:02Z', content: 'How are you?' },
        { message_index: 3, role: 2, sent_at: '2024-01-25T10:00:03Z', content: 'Doing great!' },
      ],
      convId,
    );

    const uuid = await resolveUuid(convId);
    const result = await testPool.query(
      'SELECT count(*) as cnt FROM messages WHERE conversation_id = $1',
      [uuid],
    );
    expect(Number(result.rows[0]!.cnt)).toBe(4);
  });

  it('conversation CREATE with all optional fields populated', async () => {
    const convId = track(freshConversationId());

    const resp = await post(
      '/internal/v1/ticket-ingest/conversations',
      {
        team_id: TEAM_ID,
        medium: 1,
        channel: 1,
        status: 1,
        agent_id: AGENT_ID,
        agent_template_id: AGENT_TEMPLATE_ID,
        agent_name: AGENT_NAME,
        agent_version: AGENT_VERSION,
        environment: 1,
        created_at: '2024-01-25T10:00:00.000Z',
        external_conversation_id: 'ext-123',
        ticket_type: 'support',
        experiment_id: 'exp-001',
        billing_sku: 'voice-standard',
        from_number: '+15551234567',
        to_number: '+15559876543',
        is_outbound: true,
        language_code: 'en-US',
        parent_conversation_id: 'parent-001',
        initialization_values: { customer_id: 'C-001' },
      },
      convId,
    );
    expect(resp.status).toBe(200);

    const result = await testPool.query(
      'SELECT external_conversation_id, ticket_type, experiment_id, billing_sku, from_number, to_number, is_outbound, language_code, parent_conversation_id FROM conversations WHERE conversation_id = $1 AND org_id = $2',
      [convId, ORG_ID],
    );
    const row = result.rows[0]!;
    expect(row.external_conversation_id).toBe('ext-123');
    expect(row.ticket_type).toBe('support');
    expect(row.experiment_id).toBe('exp-001');
    expect(row.billing_sku).toBe('voice-standard');
    expect(row.from_number).toBe('+15551234567');
    expect(row.to_number).toBe('+15559876543');
    expect(row.is_outbound).toBe(true);
    expect(row.language_code).toBe('en-US');
    expect(row.parent_conversation_id).toBe('parent-001');
  });

  it('ingest atomicity — nonexistent conversation produces no orphan records', async () => {
    const ghostId = freshConversationId();
    const resp = await post(
      '/internal/v1/ticket-ingest/conversations/ingest',
      {
        conversation: { status: 3 },
        messages: [
          {
            message_index: 0,
            role: 1,
            sent_at: '2024-01-25T10:00:00Z',
            content: 'should not exist',
          },
        ],
        code_executions: [
          {
            call_index: 0,
            executed_at: '2024-01-25T10:00:00Z',
            tool_name: 'should_not_exist',
            tool_type: 1,
            status: 1,
            duration_ms: 10,
          },
        ],
      },
      ghostId,
    );
    expect(resp.status).toBe(404);

    const msgResult = await testPool.query(
      'SELECT count(*) as cnt FROM messages WHERE org_id = $1 AND conversation_id NOT IN (SELECT id FROM conversations WHERE org_id = $1)',
      [ORG_ID],
    );
    expect(Number(msgResult.rows[0]!.cnt)).toBe(0);
  });

  it('code execution with all optional fields populated', async () => {
    const convId = track(freshConversationId());
    await createValidConversation(convId);

    const resp = await post(
      '/internal/v1/ticket-ingest/code-executions',
      [
        {
          call_index: 0,
          message_index: 3,
          executed_at: '2024-01-25T10:00:05.000Z',
          tool_name: 'lookup_order',
          tool_type: 2,
          status: 1,
          duration_ms: 250,
          input: { order_id: 'ORD-123' },
          output: { status: 'shipped' },
          error: null,
          logs: [{ level: 'info', msg: 'queried API' }],
        },
      ],
      convId,
    );
    expect(resp.status).toBe(200);

    const uuid = await resolveUuid(convId);
    const result = await testPool.query(
      'SELECT call_index, message_index, tool_name, tool_type, status, duration_ms, input, output, logs FROM code_executions WHERE conversation_id = $1',
      [uuid],
    );
    const row = result.rows[0]!;
    expect(row.call_index).toBe(0);
    expect(row.message_index).toBe(3);
    expect(row.tool_name).toBe('lookup_order');
    expect(row.tool_type).toBe(2);
    expect(row.status).toBe(1);
    expect(row.duration_ms).toBe(250);
    expect(row.input).toEqual({ order_id: 'ORD-123' });
    expect(row.output).toEqual({ status: 'shipped' });
    expect(row.logs).toEqual([{ level: 'info', msg: 'queried API' }]);
  });

  it('message with tool_calls JSONB field round-trips correctly', async () => {
    const convId = track(freshConversationId());
    await createValidConversation(convId);

    const toolCalls = [
      {
        id: 'tc-001',
        type: 'function',
        function: { name: 'lookup_order', arguments: '{"order_id": "ORD-123"}' },
      },
    ];

    const resp = await post(
      '/internal/v1/ticket-ingest/messages',
      [
        {
          message_index: 0,
          role: 2,
          sent_at: '2024-01-25T10:00:00Z',
          content: null,
          tool_calls: toolCalls,
        },
      ],
      convId,
    );
    expect(resp.status).toBe(200);

    const uuid = await resolveUuid(convId);
    const result = await testPool.query(
      'SELECT tool_calls FROM messages WHERE conversation_id = $1 AND message_index = 0',
      [uuid],
    );
    expect(result.rows[0]!.tool_calls).toEqual(toolCalls);
  });

  it('message with null content is accepted', async () => {
    const convId = track(freshConversationId());
    await createValidConversation(convId);

    const resp = await post(
      '/internal/v1/ticket-ingest/messages',
      [{ message_index: 0, role: 2, sent_at: '2024-01-25T10:00:00Z', content: null }],
      convId,
    );
    expect(resp.status).toBe(200);

    const uuid = await resolveUuid(convId);
    const result = await testPool.query(
      'SELECT content FROM messages WHERE conversation_id = $1 AND message_index = 0',
      [uuid],
    );
    expect(result.rows[0]!.content).toBeNull();
  });
});
