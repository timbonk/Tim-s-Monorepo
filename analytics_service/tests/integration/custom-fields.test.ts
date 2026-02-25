import './guard.js';
import { afterAll, afterEach, beforeAll, describe, expect, it } from 'vitest';
import pg from 'pg';

const BASE_URL = process.env['ANALYTICS_URL'] ?? 'http://localhost:4000';
const ORG_ID = 'ccc00000-0000-0000-0000-000000000003';
const ORG_ID_2 = 'ddd00000-0000-0000-0000-000000000004';
const TEAM_ID = '99990000-1111-2222-3333-444455556666';
const AGENT_ID = 'a1b2c3d4-e5f6-7890-abcd-ef1234567890';
const AGENT_TEMPLATE_ID = 'f0e1d2c3-b4a5-6789-0abc-def123456789';
const AGENT_NAME = 'Custom Fields Test Agent';
const AGENT_VERSION = 23;

let testPool: pg.Pool;
const createdConversationIds: Array<{ id: string; orgId: string }> = [];
let testCounter = 0;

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
  for (const { id, orgId } of createdConversationIds) {
    await testPool.query('DELETE FROM conversations WHERE conversation_id = $1 AND org_id = $2', [
      id,
      orgId,
    ]);
  }
  createdConversationIds.length = 0;
});

const freshConversationId = (): string => {
  testCounter++;
  return `cf-test-${Date.now()}-${testCounter}`;
};

const postWithOrg = async (
  path: string,
  body: unknown,
  conversationId: string,
  orgId: string,
): Promise<Response> => {
  const url = `${BASE_URL}${path}?conversation_id=${encodeURIComponent(conversationId)}&org_id=${encodeURIComponent(orgId)}`;
  return fetch(url, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      Authorization: 'Bearer test-token',
      'X-Team-Id': orgId,
    },
    body: JSON.stringify(body),
  });
};

const post = async (path: string, body: unknown, conversationId: string): Promise<Response> =>
  postWithOrg(path, body, conversationId, ORG_ID);

const track = (conversationId: string, orgId: string = ORG_ID): string => {
  createdConversationIds.push({ id: conversationId, orgId });
  return conversationId;
};

const createConversation = async (
  conversationId: string,
  orgId: string = ORG_ID,
): Promise<void> => {
  const resp = await postWithOrg(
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
    },
    conversationId,
    orgId,
  );
  expect(resp.status).toBe(200);
};

const createMessages = async (conversationId: string, count: number): Promise<void> => {
  const messages = [];
  for (let i = 0; i < count; i++) {
    messages.push({
      message_index: i,
      role: i % 2 === 0 ? 1 : 2,
      sent_at: new Date(Date.UTC(2024, 0, 25, 10, 0, i)).toISOString(),
      content: `Message ${i}`,
    });
  }
  const resp = await post('/internal/v1/ticket-ingest/messages', messages, conversationId);
  expect(resp.status).toBe(200);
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

const getCustomFields = async (conversationId: string, orgId: string = ORG_ID) => {
  const uuid = await resolveUuid(conversationId, orgId);
  if (uuid == null) return [];
  const result = await testPool.query(
    'SELECT field_name, string_val, number_val, boolean_val, json_val FROM custom_fields WHERE conversation_id = $1 ORDER BY field_name',
    [uuid],
  );
  return result.rows;
};

const getMessageCustomFields = async (conversationId: string) => {
  const uuid = await resolveUuid(conversationId);
  if (uuid == null) return [];
  const result = await testPool.query(
    'SELECT message_index, field_name, string_val, number_val, boolean_val, json_val FROM message_custom_fields WHERE conversation_id = $1 ORDER BY message_index, field_name',
    [uuid],
  );
  return result.rows;
};

describe('Custom fields integration', () => {
  it('writes conversation-level and message-level fields (all value types)', async () => {
    const convId = track(freshConversationId());
    await createConversation(convId);
    await createMessages(convId, 3);

    const cfResp = await post(
      '/internal/v1/ticket-ingest/custom-fields',
      [
        { field_name: 'Customer Issue Type', string_val: 'billing' },
        { field_name: 'Satisfaction Score', number_val: 4.5 },
        { field_name: 'Was Escalated', boolean_val: false },
        { field_name: 'Order Details', json_val: { order_id: 'ORD-123', items: ['widget'] } },
      ],
      convId,
    );
    expect(cfResp.status).toBe(200);

    const mcfResp = await post(
      '/internal/v1/ticket-ingest/message-custom-fields',
      [
        { message_index: 0, field_name: 'Agent Tone', string_val: 'professional' },
        { message_index: 1, field_name: 'Agent Tone', string_val: 'empathetic' },
        { message_index: 2, field_name: 'Agent Tone', string_val: 'professional' },
        { message_index: 0, field_name: 'Accuracy', boolean_val: true },
        { message_index: 1, field_name: 'Accuracy', boolean_val: false },
      ],
      convId,
    );
    expect(mcfResp.status).toBe(200);

    const cfRows = await getCustomFields(convId);
    expect(cfRows).toHaveLength(4);
    const byName = Object.fromEntries(cfRows.map((r) => [r.field_name, r]));

    expect(byName['Customer Issue Type']!.string_val).toBe('billing');
    expect(byName['Customer Issue Type']!.number_val).toBeNull();
    expect(byName['Satisfaction Score']!.number_val).toBe(4.5);
    expect(byName['Satisfaction Score']!.string_val).toBeNull();
    expect(byName['Was Escalated']!.boolean_val).toBe(false);
    expect(byName['Was Escalated']!.boolean_val).not.toBeNull();
    expect(byName['Order Details']!.json_val).toEqual({ order_id: 'ORD-123', items: ['widget'] });

    const mcfRows = await getMessageCustomFields(convId);
    expect(mcfRows).toHaveLength(5);
    expect(mcfRows[0]!.message_index).toBe(0);
    expect(mcfRows[0]!.field_name).toBe('Accuracy');
    expect(mcfRows[0]!.boolean_val).toBe(true);
    expect(mcfRows[1]!.field_name).toBe('Agent Tone');
    expect(mcfRows[1]!.string_val).toBe('professional');
  });

  it('second write replaces all fields via DELETE+INSERT', async () => {
    const convId = track(freshConversationId());
    await createConversation(convId);

    await post(
      '/internal/v1/ticket-ingest/custom-fields',
      [
        { field_name: 'Topic', string_val: 'billing' },
        { field_name: 'Sentiment', string_val: 'negative' },
        { field_name: 'Confidence', number_val: 0.85 },
      ],
      convId,
    );
    expect(await getCustomFields(convId)).toHaveLength(3);

    await post(
      '/internal/v1/ticket-ingest/custom-fields',
      [
        { field_name: 'Category', string_val: 'refund_request' },
        { field_name: 'Priority', number_val: 1 },
      ],
      convId,
    );

    const rows = await getCustomFields(convId);
    expect(rows).toHaveLength(2);
    expect(rows.map((r) => r.field_name)).toEqual(['Category', 'Priority']);
  });

  it('empty array clears all existing fields', async () => {
    const convId = track(freshConversationId());
    await createConversation(convId);
    await createMessages(convId, 2);

    await post(
      '/internal/v1/ticket-ingest/custom-fields',
      [{ field_name: 'Topic', string_val: 'billing' }],
      convId,
    );
    await post(
      '/internal/v1/ticket-ingest/message-custom-fields',
      [{ message_index: 0, field_name: 'Tone', string_val: 'neutral' }],
      convId,
    );
    expect(await getCustomFields(convId)).toHaveLength(1);
    expect(await getMessageCustomFields(convId)).toHaveLength(1);

    const cfResp = await post('/internal/v1/ticket-ingest/custom-fields', [], convId);
    const mcfResp = await post('/internal/v1/ticket-ingest/message-custom-fields', [], convId);
    expect(cfResp.status).toBe(200);
    expect(mcfResp.status).toBe(200);

    expect(await getCustomFields(convId)).toHaveLength(0);
    expect(await getMessageCustomFields(convId)).toHaveLength(0);
  });

  it('404 when conversation does not exist', async () => {
    const ghostId = 'ghost-' + crypto.randomUUID();

    const cfResp = await post(
      '/internal/v1/ticket-ingest/custom-fields',
      [{ field_name: 'orphan', string_val: 'nope' }],
      ghostId,
    );
    const mcfResp = await post(
      '/internal/v1/ticket-ingest/message-custom-fields',
      [{ message_index: 0, field_name: 'orphan', string_val: 'nope' }],
      ghostId,
    );

    expect(cfResp.status).toBe(404);
    expect(mcfResp.status).toBe(404);
  });

  it('idempotent: same payload sent twice produces same result', async () => {
    const convId = track(freshConversationId());
    await createConversation(convId);
    await createMessages(convId, 2);

    const cfPayload = [
      { field_name: 'Topic', string_val: 'returns' },
      { field_name: 'Score', number_val: 7.2 },
    ];
    const mcfPayload = [
      { message_index: 0, field_name: 'Tone', string_val: 'friendly' },
      { message_index: 1, field_name: 'Tone', string_val: 'neutral' },
    ];

    await post('/internal/v1/ticket-ingest/custom-fields', cfPayload, convId);
    await post('/internal/v1/ticket-ingest/message-custom-fields', mcfPayload, convId);
    await post('/internal/v1/ticket-ingest/custom-fields', cfPayload, convId);
    await post('/internal/v1/ticket-ingest/message-custom-fields', mcfPayload, convId);

    const cfRows = await getCustomFields(convId);
    expect(cfRows).toHaveLength(2);
    expect(cfRows[1]!.string_val).toBe('returns');

    const mcfRows = await getMessageCustomFields(convId);
    expect(mcfRows).toHaveLength(2);
    expect(mcfRows[0]!.string_val).toBe('friendly');
  });

  it('field with all-null values is stored', async () => {
    const convId = track(freshConversationId());
    await createConversation(convId);

    const resp = await post(
      '/internal/v1/ticket-ingest/custom-fields',
      [{ field_name: 'Order ID' }, { field_name: 'Callback Number' }],
      convId,
    );
    expect(resp.status).toBe(200);

    const rows = await getCustomFields(convId);
    expect(rows).toHaveLength(2);
    expect(rows[0]!.field_name).toBe('Callback Number');
    expect(rows[0]!.string_val).toBeNull();
    expect(rows[0]!.number_val).toBeNull();
    expect(rows[0]!.boolean_val).toBeNull();
    expect(rows[0]!.json_val).toBeNull();
  });

  it('custom fields are isolated between orgs', async () => {
    const sharedConvId = freshConversationId();
    track(sharedConvId, ORG_ID);
    track(sharedConvId, ORG_ID_2);

    await createConversation(sharedConvId, ORG_ID);
    await createConversation(sharedConvId, ORG_ID_2);

    await post(
      '/internal/v1/ticket-ingest/custom-fields',
      [{ field_name: 'Topic', string_val: 'billing' }],
      sharedConvId,
    );
    await postWithOrg(
      '/internal/v1/ticket-ingest/custom-fields',
      [{ field_name: 'Topic', string_val: 'technical_support' }],
      sharedConvId,
      ORG_ID_2,
    );

    const org1Rows = await getCustomFields(sharedConvId, ORG_ID);
    const org2Rows = await getCustomFields(sharedConvId, ORG_ID_2);

    expect(org1Rows).toHaveLength(1);
    expect(org1Rows[0]!.string_val).toBe('billing');

    expect(org2Rows).toHaveLength(1);
    expect(org2Rows[0]!.string_val).toBe('technical_support');
  });
});
