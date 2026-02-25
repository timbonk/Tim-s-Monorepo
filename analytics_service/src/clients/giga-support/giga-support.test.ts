import { describe, it, expect, vi, beforeEach } from 'vitest';

const IS_LIVE = process.env.LIVE_CLIENT_TESTS === 'true';

// -- Mocked suite --

describe.skipIf(IS_LIVE)('Giga Support client (mocked)', () => {
  let fetchSpy: ReturnType<typeof vi.spyOn>;

  beforeEach(() => {
    vi.resetModules();
    vi.resetAllMocks();

    vi.doMock('src/clients/vault/index.js', () => {
      const secrets: Record<string, string> = {
        POLICY_BACKEND_URL: 'https://policy.example.com',
        ANALYTICS_API_TOKEN: 'test-token',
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

  // -- validateTeamMembership --

  it('validateTeamMembership — returns true when user is a member', async () => {
    fetchSpy.mockResolvedValueOnce(mockFetchResponse(JSON.stringify({ is_member: true })));

    const { validateTeamMembership } = await import('./index.js');
    const result = await validateTeamMembership({
      userId: 'user-1',
      teamId: 'team-1',
      orgId: 'org-1',
    });

    expect(result).toBe(true);

    expect(fetchSpy).toHaveBeenCalledTimes(1);
    const [url, opts] = fetchSpy.mock.calls[0]!;
    expect(url).toBe('https://policy.example.com/accounts/validate_team_membership');
    expect(opts?.method).toBe('POST');
    expect(opts?.headers).toEqual(
      expect.objectContaining({
        'Content-Type': 'application/json',
        Authorization: 'Bearer test-token',
      }),
    );

    const body = JSON.parse(opts?.body as string);
    expect(body).toEqual({ user_id: 'user-1', org_id: 'org-1', team_id: 'team-1' });
  });

  it('validateTeamMembership — returns false when user is not a member', async () => {
    fetchSpy.mockResolvedValueOnce(mockFetchResponse(JSON.stringify({ is_member: false })));

    const { validateTeamMembership } = await import('./index.js');
    const result = await validateTeamMembership({
      userId: 'user-1',
      teamId: 'team-1',
      orgId: 'org-1',
    });

    expect(result).toBe(false);
  });

  it('validateTeamMembership — returns false on HTTP error', async () => {
    fetchSpy.mockResolvedValueOnce(mockFetchResponse('internal error', 500));

    const { validateTeamMembership } = await import('./index.js');
    const result = await validateTeamMembership({
      userId: 'user-1',
      teamId: 'team-1',
      orgId: 'org-1',
    });

    expect(result).toBe(false);
  });

  it('validateTeamMembership — returns false on invalid JSON', async () => {
    fetchSpy.mockResolvedValueOnce(mockFetchResponse('<<<not json>>>'));

    const { validateTeamMembership } = await import('./index.js');
    const result = await validateTeamMembership({
      userId: 'user-1',
      teamId: 'team-1',
      orgId: 'org-1',
    });

    expect(result).toBe(false);
  });

  it('validateTeamMembership — returns false on Zod validation failure', async () => {
    fetchSpy.mockResolvedValueOnce(
      mockFetchResponse(JSON.stringify({ wrong_field: 'unexpected' })),
    );

    const { validateTeamMembership } = await import('./index.js');
    const result = await validateTeamMembership({
      userId: 'user-1',
      teamId: 'team-1',
      orgId: 'org-1',
    });

    expect(result).toBe(false);
  });

  it('validateTeamMembership — returns false on network error', async () => {
    fetchSpy.mockRejectedValueOnce(new Error('network failure'));

    const { validateTeamMembership } = await import('./index.js');
    const result = await validateTeamMembership({
      userId: 'user-1',
      teamId: 'team-1',
      orgId: 'org-1',
    });

    expect(result).toBe(false);
  });
});

// -- Live suite --

describe.runIf(IS_LIVE)('Giga Support client (live)', () => {
  let testUserId: string;
  let testOrgId: string;
  let testTeamId: string;

  beforeEach(async () => {
    const { getSecrets } = await import('src/clients/vault/index.js');
    const secrets = await getSecrets([
      'GIGA_SUPPORT_TEST_USER_ID',
      'GIGA_SUPPORT_TEST_ORG_ID',
      'GIGA_SUPPORT_TEST_TEAM_ID',
    ] as const);
    testUserId = secrets.GIGA_SUPPORT_TEST_USER_ID;
    testOrgId = secrets.GIGA_SUPPORT_TEST_ORG_ID;
    testTeamId = secrets.GIGA_SUPPORT_TEST_TEAM_ID;
  });

  it('validateTeamMembership — returns true for known member', { timeout: 10_000 }, async () => {
    const { validateTeamMembership } = await import('./index.js');
    const result = await validateTeamMembership({
      userId: testUserId,
      teamId: testTeamId,
      orgId: testOrgId,
    });

    expect(result).toBe(true);
  });

  it(
    'validateTeamMembership — returns false for non-existent user',
    { timeout: 10_000 },
    async () => {
      const { validateTeamMembership } = await import('./index.js');
      const result = await validateTeamMembership({
        userId: '00000000-0000-0000-0000-000000000000',
        teamId: testTeamId,
        orgId: testOrgId,
      });

      expect(result).toBe(false);
    },
  );
});
