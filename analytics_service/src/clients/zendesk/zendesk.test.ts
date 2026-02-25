import { describe, it, expect, vi, beforeEach } from 'vitest';

const IS_LIVE = process.env.LIVE_CLIENT_TESTS === 'true';

const TEST_SUBDOMAIN = 'testcompany';
const TEST_ACCESS_TOKEN = 'test-access-token';
const TEST_OAUTH_CODE = 'test-oauth-code';

// -- Mocked suite --

describe.skipIf(IS_LIVE)('Zendesk client (mocked)', () => {
  let fetchSpy: ReturnType<typeof vi.spyOn>;

  beforeEach(() => {
    vi.resetModules();
    vi.resetAllMocks();

    vi.doMock('src/clients/vault/index.js', () => {
      const secrets: Record<string, string> = {
        ZENDESK_CLIENT_ID: 'test-client-id',
        ZENDESK_CLIENT_SECRET: 'test-client-secret',
        ZENDESK_REDIRECT_URL: 'https://example.com/callback',
      };
      const getSecret = vi.fn().mockImplementation((name: string) => {
        return Promise.resolve(secrets[name] ?? `mock-${name}`);
      });
      const getSecrets = vi.fn().mockImplementation((names: string[]) => {
        return Promise.resolve(
          Object.fromEntries(names.map((n) => [n, secrets[n] ?? `mock-${n}`])),
        );
      });
      return { getSecret, getSecrets };
    });

    vi.doMock('src/logger.js', () => ({
      logger: { info: vi.fn(), warn: vi.fn(), error: vi.fn() },
    }));

    fetchSpy = vi.spyOn(globalThis, 'fetch');
  });

  const mockFetchResponse = (body: string, status = 200): Response =>
    new Response(body, {
      status,
      statusText: status === 200 ? 'OK' : 'Internal Server Error',
      headers: { 'Content-Type': 'application/json' },
    });

  // -- subdomain validation --

  it('rejects subdomain with URL-special characters', async () => {
    const { exchangeCodeForToken, listTickets } = await import('./index.js');

    await expect(exchangeCodeForToken('evil.com#', 'code')).rejects.toThrow(
      /Invalid Zendesk subdomain/,
    );
    await expect(listTickets('evil.com/', 'token')).rejects.toThrow(/Invalid Zendesk subdomain/);
    await expect(listTickets('evil.com@', 'token')).rejects.toThrow(/Invalid Zendesk subdomain/);
  });

  // -- exchangeCodeForToken --

  it('exchangeCodeForToken — happy path', async () => {
    fetchSpy.mockResolvedValueOnce(
      mockFetchResponse(
        JSON.stringify({
          access_token: 'new-token-123',
          token_type: 'bearer',
          scope: 'read write',
        }),
      ),
    );

    const { exchangeCodeForToken } = await import('./index.js');
    const result = await exchangeCodeForToken(TEST_SUBDOMAIN, TEST_OAUTH_CODE);

    expect(result.access_token).toBe('new-token-123');
    expect(result.token_type).toBe('bearer');

    expect(fetchSpy).toHaveBeenCalledTimes(1);
    const [url, opts] = fetchSpy.mock.calls[0];
    expect(url.toString()).toContain(`${TEST_SUBDOMAIN}.zendesk.com/oauth/tokens`);
    expect(opts?.method).toBe('POST');

    const body = JSON.parse(opts?.body as string);
    expect(body.grant_type).toBe('authorization_code');
    expect(body.code).toBe(TEST_OAUTH_CODE);
    expect(body.client_id).toBe('test-client-id');
    expect(body.client_secret).toBe('test-client-secret');
    expect(body.redirect_uri).toBe('https://example.com/callback');
  });

  it('exchangeCodeForToken — HTTP error', async () => {
    fetchSpy.mockResolvedValueOnce(mockFetchResponse('invalid grant', 401));

    const { exchangeCodeForToken } = await import('./index.js');
    await expect(exchangeCodeForToken(TEST_SUBDOMAIN, TEST_OAUTH_CODE)).rejects.toThrow(
      /Zendesk OAuth token exchange failed \(401\)/,
    );
  });

  it('exchangeCodeForToken — invalid JSON', async () => {
    fetchSpy.mockResolvedValueOnce(mockFetchResponse('not json {{{'));

    const { exchangeCodeForToken } = await import('./index.js');
    await expect(exchangeCodeForToken(TEST_SUBDOMAIN, TEST_OAUTH_CODE)).rejects.toThrow(
      /Zendesk OAuth token exchange returned invalid JSON/,
    );
  });

  it('exchangeCodeForToken — Zod validation failure', async () => {
    fetchSpy.mockResolvedValueOnce(mockFetchResponse(JSON.stringify({ wrong_field: 'oops' })));

    const { exchangeCodeForToken } = await import('./index.js');
    await expect(exchangeCodeForToken(TEST_SUBDOMAIN, TEST_OAUTH_CODE)).rejects.toThrow();
  });

  // -- verifyToken --

  it('verifyToken — happy path', async () => {
    fetchSpy.mockResolvedValueOnce(
      mockFetchResponse(
        JSON.stringify({
          user: {
            id: 12345,
            email: 'agent@example.com',
            name: 'Test Agent',
            role: 'admin',
            locale: 'en-US',
          },
        }),
      ),
    );

    const { verifyToken } = await import('./index.js');
    const user = await verifyToken(TEST_SUBDOMAIN, TEST_ACCESS_TOKEN);

    expect(user.id).toBe(12345);
    expect(user.email).toBe('agent@example.com');
    expect(user.name).toBe('Test Agent');
    expect(user.role).toBe('admin');

    const [url, opts] = fetchSpy.mock.calls[0];
    expect(url.toString()).toContain(`${TEST_SUBDOMAIN}.zendesk.com/api/v2/users/me.json`);
    expect(opts?.headers).toHaveProperty('Authorization', `Bearer ${TEST_ACCESS_TOKEN}`);
  });

  it('verifyToken — HTTP error', async () => {
    fetchSpy.mockResolvedValueOnce(mockFetchResponse('unauthorized', 401));

    const { verifyToken } = await import('./index.js');
    await expect(verifyToken(TEST_SUBDOMAIN, TEST_ACCESS_TOKEN)).rejects.toThrow(
      /Zendesk verify token failed \(401\)/,
    );
  });

  // -- listTickets --

  it('listTickets — happy path with pagination', async () => {
    fetchSpy.mockResolvedValueOnce(
      mockFetchResponse(
        JSON.stringify({
          tickets: [
            {
              id: 1,
              subject: 'Help me',
              description: 'I need help',
              status: 'open',
              priority: 'high',
              requester_id: 100,
              assignee_id: 200,
              organization_id: 300,
              tags: ['urgent'],
              created_at: '2025-01-01T00:00:00Z',
              updated_at: '2025-01-02T00:00:00Z',
            },
          ],
          next_page: 'https://testcompany.zendesk.com/api/v2/tickets.json?page=2',
          count: 50,
        }),
      ),
    );

    const { listTickets } = await import('./index.js');
    const result = await listTickets(TEST_SUBDOMAIN, TEST_ACCESS_TOKEN, { page: 1, perPage: 25 });

    expect(result.tickets).toHaveLength(1);
    const ticket = result.tickets[0];
    if (ticket == null) throw new Error('expected ticket');
    expect(ticket.id).toBe(1);
    expect(ticket.subject).toBe('Help me');
    expect(result.nextPage).toContain('page=2');
    expect(result.count).toBe(50);

    const [url] = fetchSpy.mock.calls[0];
    const urlStr = url.toString();
    expect(urlStr).toContain('sort_by=created_at');
    expect(urlStr).toContain('sort_order=desc');
    expect(urlStr).toContain('page=1');
    expect(urlStr).toContain('per_page=25');
  });

  it('listTickets — HTTP error', async () => {
    fetchSpy.mockResolvedValueOnce(mockFetchResponse('rate limited', 429));

    const { listTickets } = await import('./index.js');
    await expect(listTickets(TEST_SUBDOMAIN, TEST_ACCESS_TOKEN)).rejects.toThrow(
      /Zendesk list tickets failed \(429\)/,
    );
  });

  it('listTickets — Zod validation failure', async () => {
    fetchSpy.mockResolvedValueOnce(mockFetchResponse(JSON.stringify({ not_tickets: [] })));

    const { listTickets } = await import('./index.js');
    await expect(listTickets(TEST_SUBDOMAIN, TEST_ACCESS_TOKEN)).rejects.toThrow();
  });

  // -- getTicketComments --

  it('getTicketComments — happy path', async () => {
    fetchSpy.mockResolvedValueOnce(
      mockFetchResponse(
        JSON.stringify({
          comments: [
            {
              id: 9001,
              type: 'Comment',
              author_id: 100,
              body: 'Hello, I need help.',
              html_body: '<p>Hello, I need help.</p>',
              plain_body: 'Hello, I need help.',
              public: true,
              created_at: '2025-01-01T00:00:00Z',
            },
            {
              id: 9002,
              type: 'Comment',
              author_id: 200,
              body: 'Sure, let me help.',
              html_body: '<p>Sure, let me help.</p>',
              plain_body: 'Sure, let me help.',
              public: true,
              created_at: '2025-01-01T01:00:00Z',
            },
          ],
        }),
      ),
    );

    const { getTicketComments } = await import('./index.js');
    const comments = await getTicketComments(TEST_SUBDOMAIN, TEST_ACCESS_TOKEN, 42);

    expect(comments).toHaveLength(2);
    const first = comments[0];
    const second = comments[1];
    if (first == null || second == null) throw new Error('expected two comments');
    expect(first.id).toBe(9001);
    expect(first.body).toBe('Hello, I need help.');
    expect(second.id).toBe(9002);

    const [url] = fetchSpy.mock.calls[0];
    expect(url.toString()).toContain('/api/v2/tickets/42/comments.json');
  });

  it('getTicketComments — HTTP error', async () => {
    fetchSpy.mockResolvedValueOnce(mockFetchResponse('not found', 404));

    const { getTicketComments } = await import('./index.js');
    await expect(getTicketComments(TEST_SUBDOMAIN, TEST_ACCESS_TOKEN, 99999)).rejects.toThrow(
      /Zendesk get ticket comments failed \(404\)/,
    );
  });

  it('getTicketComments — invalid JSON', async () => {
    fetchSpy.mockResolvedValueOnce(mockFetchResponse('<<<bad>>>'));

    const { getTicketComments } = await import('./index.js');
    await expect(getTicketComments(TEST_SUBDOMAIN, TEST_ACCESS_TOKEN, 1)).rejects.toThrow(
      /Zendesk get ticket comments returned invalid JSON/,
    );
  });
});

// -- Live suite --

describe.runIf(IS_LIVE)('Zendesk client (live)', () => {
  let subdomain: string;
  let accessToken: string;

  beforeEach(async () => {
    const { getSecret } = await import('src/clients/vault/index.js');
    [subdomain, accessToken] = await Promise.all([
      getSecret('ZENDESK_TEST_SUBDOMAIN'),
      getSecret('ZENDESK_TEST_OAUTH_TOKEN'),
    ]);
  });

  // -- verifyToken --

  it('verifyToken — round-trip with real credentials', { timeout: 30_000 }, async () => {
    const { verifyToken } = await import('./index.js');
    const user = await verifyToken(subdomain, accessToken);

    expect(user.id).toBeGreaterThan(0);
    expect(user.email).toBeTruthy();
    expect(user.name).toBeTruthy();
    expect(user.role).toBeTruthy();
  });

  // -- listTickets --

  it('listTickets — fetches at least one ticket', { timeout: 30_000 }, async () => {
    const { listTickets } = await import('./index.js');
    const result = await listTickets(subdomain, accessToken, { perPage: 5 });

    expect(result.tickets.length).toBeGreaterThan(0);
    expect(result.count).toBeGreaterThan(0);

    const ticket = result.tickets[0];
    if (ticket == null) throw new Error('expected at least one ticket');
    expect(ticket.id).toBeGreaterThan(0);
    expect(ticket.status).toBeTruthy();
    expect(ticket.created_at).toBeTruthy();
    expect(ticket.updated_at).toBeTruthy();
    expect(Array.isArray(ticket.tags)).toBe(true);
  });

  it('listTickets — respects perPage parameter', { timeout: 30_000 }, async () => {
    const { listTickets } = await import('./index.js');
    const result = await listTickets(subdomain, accessToken, { perPage: 1 });

    expect(result.tickets).toHaveLength(1);
  });

  // -- getTicketComments --

  it('getTicketComments — fetches comments for first ticket', { timeout: 30_000 }, async () => {
    const { listTickets, getTicketComments } = await import('./index.js');

    const { tickets } = await listTickets(subdomain, accessToken, { perPage: 1 });
    expect(tickets.length).toBeGreaterThan(0);

    const firstTicket = tickets[0];
    if (firstTicket == null) throw new Error('expected at least one ticket');
    const comments = await getTicketComments(subdomain, accessToken, firstTicket.id);

    expect(comments.length).toBeGreaterThan(0);
    const firstComment = comments[0];
    if (firstComment == null) throw new Error('expected at least one comment');
    expect(firstComment.id).toBeGreaterThan(0);
    expect(firstComment.created_at).toBeTruthy();
    expect(typeof firstComment.public).toBe('boolean');
    expect(firstComment.author_id).toBeGreaterThan(0);
  });
});
