import { describe, it, expect, vi, beforeEach } from 'vitest';

const IS_LIVE = process.env.LIVE_CLIENT_TESTS === 'true';

// -- Mocked suite --

describe.skipIf(IS_LIVE)('Slack client (mocked)', () => {
  const mockAuthTest = vi.fn();
  const mockUsersLookupByEmail = vi.fn();
  const mockConversationsOpen = vi.fn();
  const mockConversationsList = vi.fn();
  const mockChatPostMessage = vi.fn();
  const mockOauthV2Access = vi.fn();

  beforeEach(() => {
    vi.resetModules();
    vi.resetAllMocks();

    vi.doMock('@slack/web-api', () => ({
      WebClient: class {
        auth = { test: mockAuthTest };
        users = { lookupByEmail: mockUsersLookupByEmail };
        conversations = { open: mockConversationsOpen, list: mockConversationsList };
        chat = { postMessage: mockChatPostMessage };
        oauth = { v2: { access: mockOauthV2Access } };
      },
    }));

    const vaultSecrets: Record<string, string> = {
      SLACK_CLIENT_ID: 'test-client-id',
      SLACK_CLIENT_SECRET: 'test-client-secret',
      SLACK_REDIRECT_URI: 'https://example.com/callback',
    };

    vi.doMock('src/clients/vault/index.js', () => ({
      getSecret: vi.fn().mockImplementation((name: string) => {
        return Promise.resolve(vaultSecrets[name] ?? `mock-${name}`);
      }),
      getSecrets: vi.fn().mockImplementation((names: readonly string[]) => {
        const result: Record<string, string> = {};
        for (const name of names) {
          result[name] = vaultSecrets[name] ?? `mock-${name}`;
        }
        return Promise.resolve(result);
      }),
    }));
  });

  // -- oauthAccess --

  it('oauthAccess — happy path', async () => {
    const oauthPayload = {
      ok: true,
      access_token: 'xoxb-test-token',
      token_type: 'bot',
      scope: 'chat:write',
      bot_user_id: 'U123',
      app_id: 'A123',
      team: { id: 'T123', name: 'Test Team' },
      authed_user: { id: 'U456' },
    };
    mockOauthV2Access.mockResolvedValueOnce(oauthPayload);

    const { oauthAccess } = await import('./index.js');
    const result = await oauthAccess('test-code');

    expect(result.ok).toBe(true);
    expect(result.access_token).toBe('xoxb-test-token');
    expect(result.team?.id).toBe('T123');
  });

  it('oauthAccess — sends correct args from vault secrets', async () => {
    mockOauthV2Access.mockResolvedValueOnce({ ok: true, access_token: 'xoxb-123' });

    const { oauthAccess } = await import('./index.js');
    await oauthAccess('my-auth-code');

    expect(mockOauthV2Access).toHaveBeenCalledWith({
      client_id: 'test-client-id',
      client_secret: 'test-client-secret',
      code: 'my-auth-code',
      redirect_uri: 'https://example.com/callback',
    });
  });

  it('oauthAccess — SDK error propagates', async () => {
    mockOauthV2Access.mockRejectedValueOnce(new Error('invalid_code'));

    const { oauthAccess } = await import('./index.js');
    await expect(oauthAccess('bad-code')).rejects.toThrow('invalid_code');
  });

  // -- authTest --

  it('authTest — happy path', async () => {
    const payload = { ok: true, url: 'https://test.slack.com/', team: 'Test', user: 'bot' };
    mockAuthTest.mockResolvedValueOnce(payload);

    const { authTest } = await import('./index.js');
    const result = await authTest('xoxb-token');

    expect(result.ok).toBe(true);
    expect(result.team).toBe('Test');
    expect(mockAuthTest).toHaveBeenCalledWith({ token: 'xoxb-token' });
  });

  // -- usersLookupByEmail --

  it('usersLookupByEmail — happy path', async () => {
    const payload = { ok: true, user: { id: 'U123', name: 'testuser' } };
    mockUsersLookupByEmail.mockResolvedValueOnce(payload);

    const { usersLookupByEmail } = await import('./index.js');
    const result = await usersLookupByEmail('xoxb-token', 'user@example.com');

    expect(result.ok).toBe(true);
    expect(result.user?.id).toBe('U123');
    expect(mockUsersLookupByEmail).toHaveBeenCalledWith({
      token: 'xoxb-token',
      email: 'user@example.com',
    });
  });

  // -- conversationsOpen --

  it('conversationsOpen — happy path', async () => {
    const payload = { ok: true, channel: { id: 'C123' } };
    mockConversationsOpen.mockResolvedValueOnce(payload);

    const { conversationsOpen } = await import('./index.js');
    const result = await conversationsOpen('xoxb-token', 'U123,U456');

    expect(result.ok).toBe(true);
    expect(result.channel?.id).toBe('C123');
    expect(mockConversationsOpen).toHaveBeenCalledWith({
      token: 'xoxb-token',
      users: 'U123,U456',
    });
  });

  // -- conversationsList --

  it('conversationsList — happy path with options', async () => {
    const payload = {
      ok: true,
      channels: [{ id: 'C1' }, { id: 'C2' }],
      response_metadata: { next_cursor: 'abc' },
    };
    mockConversationsList.mockResolvedValueOnce(payload);

    const { conversationsList } = await import('./index.js');
    const result = await conversationsList('xoxb-token', {
      types: 'public_channel',
      limit: 100,
      cursor: 'prev-cursor',
    });

    expect(result.ok).toBe(true);
    expect(result.channels).toHaveLength(2);
    expect(mockConversationsList).toHaveBeenCalledWith({
      token: 'xoxb-token',
      types: 'public_channel',
      limit: 100,
      cursor: 'prev-cursor',
    });
  });

  it('conversationsList — empty options', async () => {
    mockConversationsList.mockResolvedValueOnce({ ok: true, channels: [] });

    const { conversationsList } = await import('./index.js');
    await conversationsList('xoxb-token', {});

    expect(mockConversationsList).toHaveBeenCalledWith({ token: 'xoxb-token' });
  });

  // -- chatPostMessage --

  it('chatPostMessage — happy path', async () => {
    const payload = { ok: true, channel: 'C123', ts: '1234567890.123456' };
    mockChatPostMessage.mockResolvedValueOnce(payload);

    const { chatPostMessage } = await import('./index.js');
    const result = await chatPostMessage('xoxb-token', {
      channel: 'C123',
      text: 'Hello world',
    });

    expect(result.ok).toBe(true);
    expect(result.ts).toBe('1234567890.123456');
    expect(mockChatPostMessage).toHaveBeenCalledWith({
      token: 'xoxb-token',
      channel: 'C123',
      text: 'Hello world',
    });
  });

  it('chatPostMessage — with thread_ts', async () => {
    mockChatPostMessage.mockResolvedValueOnce({ ok: true });

    const { chatPostMessage } = await import('./index.js');
    await chatPostMessage('xoxb-token', {
      channel: 'C123',
      text: 'Reply',
      thread_ts: '1234567890.000000',
    });

    expect(mockChatPostMessage).toHaveBeenCalledWith({
      token: 'xoxb-token',
      channel: 'C123',
      text: 'Reply',
      thread_ts: '1234567890.000000',
    });
  });

  // -- Error handling --

  it('SDK platform error — propagates with error code', async () => {
    const error = new Error('An API error occurred: invalid_auth');
    mockAuthTest.mockRejectedValueOnce(error);

    const { authTest } = await import('./index.js');
    await expect(authTest('bad-token')).rejects.toThrow('invalid_auth');
  });

  it('network error — propagates', async () => {
    mockAuthTest.mockRejectedValueOnce(new Error('ECONNREFUSED'));

    const { authTest } = await import('./index.js');
    await expect(authTest('xoxb-token')).rejects.toThrow('ECONNREFUSED');
  });
});

// -- Live suite --

describe.runIf(IS_LIVE)('Slack client (live)', () => {
  let botToken: string;
  let testChannelId: string;
  let testUserEmail: string;

  beforeEach(async () => {
    const VaultClient = await import('src/clients/vault/index.js');
    const secrets = await VaultClient.getSecrets([
      'SLACK_BOT_TOKEN',
      'SLACK_TEST_CHANNEL_ID',
      'SLACK_TEST_USER_EMAIL',
    ] as const);
    botToken = secrets.SLACK_BOT_TOKEN;
    testChannelId = secrets.SLACK_TEST_CHANNEL_ID;
    testUserEmail = secrets.SLACK_TEST_USER_EMAIL;
  });

  it('authTest — validates bot token', { timeout: 15_000 }, async () => {
    const { authTest } = await import('./index.js');
    const result = await authTest(botToken);

    expect(result.ok).toBe(true);
    expect(result.user_id).toEqual(expect.any(String));
  });

  it('usersLookupByEmail — finds test user', { timeout: 15_000 }, async () => {
    const { usersLookupByEmail } = await import('./index.js');
    const result = await usersLookupByEmail(botToken, testUserEmail);

    expect(result.ok).toBe(true);
    expect(result.user?.id).toEqual(expect.any(String));
  });

  it('conversationsOpen — opens DM with test user', { timeout: 15_000 }, async () => {
    const { usersLookupByEmail, conversationsOpen } = await import('./index.js');
    const lookup = await usersLookupByEmail(botToken, testUserEmail);
    expect(lookup.user?.id).toEqual(expect.any(String));
    const userId = lookup.user?.id ?? '';

    const result = await conversationsOpen(botToken, userId);

    expect(result.ok).toBe(true);
    expect(result.channel?.id).toEqual(expect.any(String));
  });

  it('conversationsList — lists channels', { timeout: 15_000 }, async () => {
    const { conversationsList } = await import('./index.js');
    const result = await conversationsList(botToken, {
      types: 'public_channel',
      limit: 5,
    });

    expect(result.ok).toBe(true);
    expect(result.channels).toEqual(expect.any(Array));
  });

  it('chatPostMessage — posts and replies in test channel', { timeout: 15_000 }, async () => {
    const { chatPostMessage } = await import('./index.js');

    const message = await chatPostMessage(botToken, {
      channel: testChannelId,
      text: `[live test] ${new Date().toISOString()}`,
    });

    expect(message.ok).toBe(true);
    expect(message.ts).toEqual(expect.any(String));
    const threadTs = message.ts ?? '';

    const reply = await chatPostMessage(botToken, {
      channel: testChannelId,
      text: '[live test] thread reply',
      thread_ts: threadTs,
    });

    expect(reply.ok).toBe(true);
  });
});
