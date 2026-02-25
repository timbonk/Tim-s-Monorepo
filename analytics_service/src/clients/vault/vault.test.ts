import { describe, it, expect, vi, beforeEach } from 'vitest';

const IS_LIVE = process.env.LIVE_CLIENT_TESTS === 'true';

const mockSend = vi.fn();

const ENV_PREFIX = process.env.ENV ?? 'test';
const prefixed = (name: string) => `${ENV_PREFIX}/${name}`;

describe.skipIf(IS_LIVE)('Vault client (mocked)', () => {
  beforeEach(() => {
    vi.resetModules();
    mockSend.mockReset();

    vi.doMock('@aws-sdk/client-secrets-manager', () => ({
      SecretsManagerClient: class {
        send = mockSend;
      },
      GetSecretValueCommand: class {
        SecretId: string;
        constructor(args: { SecretId: string }) {
          this.SecretId = args.SecretId;
        }
      },
      BatchGetSecretValueCommand: class {
        SecretIdList: string[];
        constructor(args: { SecretIdList: string[] }) {
          this.SecretIdList = args.SecretIdList;
        }
      },
    }));

    vi.doMock('src/logger.js', () => ({
      logger: { info: vi.fn(), warn: vi.fn(), error: vi.fn() },
    }));
  });

  // -- getSecret --

  describe('getSecret', () => {
    it('returns secret from primary region', async () => {
      mockSend.mockResolvedValueOnce({ SecretString: 'my-secret-value' });

      const { getSecret } = await import('./index.js');
      const value = await getSecret('API_KEY');

      expect(value).toBe('my-secret-value');
      expect(mockSend).toHaveBeenCalledTimes(1);
    });

    it('falls back to secondary region on primary failure', async () => {
      mockSend
        .mockRejectedValueOnce(new Error('primary region unavailable'))
        .mockResolvedValueOnce({ SecretString: 'fallback-value' });

      const { getSecret } = await import('./index.js');
      const value = await getSecret('API_KEY');

      expect(value).toBe('fallback-value');
      expect(mockSend).toHaveBeenCalledTimes(2);
    });

    it('throws when secret is not found (null SecretString)', async () => {
      mockSend.mockResolvedValueOnce({ SecretString: null });

      const { getSecret } = await import('./index.js');
      await expect(getSecret('MISSING_KEY')).rejects.toThrow('Secret not found: MISSING_KEY');
    });

    it('throws when secret is not found (undefined SecretString)', async () => {
      mockSend.mockResolvedValueOnce({});

      const { getSecret } = await import('./index.js');
      await expect(getSecret('MISSING_KEY')).rejects.toThrow('Secret not found: MISSING_KEY');
    });

    it('throws when both regions fail', async () => {
      mockSend
        .mockRejectedValueOnce(new Error('primary down'))
        .mockRejectedValueOnce(new Error('fallback down'));

      const { getSecret } = await import('./index.js');
      await expect(getSecret('API_KEY')).rejects.toThrow('fallback down');
    });

    it('caches secret on subsequent calls', async () => {
      mockSend.mockResolvedValueOnce({ SecretString: 'cached-value' });

      const { getSecret } = await import('./index.js');
      const first = await getSecret('CACHED_KEY');
      const second = await getSecret('CACHED_KEY');

      expect(first).toBe('cached-value');
      expect(second).toBe('cached-value');
      expect(mockSend).toHaveBeenCalledTimes(1);
    });

    it('deduplicates concurrent requests for the same key', async () => {
      let resolveSecret: (value: { SecretString: string }) => void;
      mockSend.mockReturnValueOnce(
        new Promise((resolve) => {
          resolveSecret = resolve;
        }),
      );

      const { getSecret } = await import('./index.js');
      const p1 = getSecret('DEDUP_KEY');
      const p2 = getSecret('DEDUP_KEY');

      resolveSecret!({ SecretString: 'deduped' });

      const [v1, v2] = await Promise.all([p1, p2]);
      expect(v1).toBe('deduped');
      expect(v2).toBe('deduped');
      expect(mockSend).toHaveBeenCalledTimes(1);
    });
  });

  // -- getSecrets --

  describe('getSecrets', () => {
    it('batch fetches multiple secrets', async () => {
      mockSend.mockResolvedValueOnce({
        SecretValues: [
          { Name: prefixed('DB_HOST'), SecretString: 'localhost' },
          { Name: prefixed('DB_PASS'), SecretString: 'hunter2' },
        ],
        Errors: [],
      });

      const { getSecrets } = await import('./index.js');
      const secrets = await getSecrets(['DB_HOST', 'DB_PASS'] as const);

      expect(secrets.DB_HOST).toBe('localhost');
      expect(secrets.DB_PASS).toBe('hunter2');
      expect(mockSend).toHaveBeenCalledTimes(1);
    });

    it('throws when batch response has errors for a secret', async () => {
      mockSend.mockResolvedValueOnce({
        SecretValues: [],
        Errors: [
          {
            SecretId: prefixed('BAD_KEY'),
            Message: 'not found',
            ErrorCode: 'ResourceNotFoundException',
          },
        ],
      });

      const { getSecrets } = await import('./index.js');
      await expect(getSecrets(['BAD_KEY'] as const)).rejects.toThrow('Secret not found: BAD_KEY');
    });

    it('throws when secret is missing from batch response', async () => {
      mockSend.mockResolvedValueOnce({
        SecretValues: [{ Name: prefixed('GOOD_KEY'), SecretString: 'ok' }],
        Errors: [],
      });

      const { getSecrets } = await import('./index.js');
      await expect(getSecrets(['GOOD_KEY', 'BAD_KEY'] as const)).rejects.toThrow(
        'Secret not found: BAD_KEY',
      );
    });

    it('returns correct record for single key', async () => {
      mockSend.mockResolvedValueOnce({
        SecretValues: [{ Name: prefixed('SOLO_KEY'), SecretString: 'only-value' }],
        Errors: [],
      });

      const { getSecrets } = await import('./index.js');
      const secrets = await getSecrets(['SOLO_KEY'] as const);

      expect(secrets).toEqual({ SOLO_KEY: 'only-value' });
    });

    it('falls back to secondary region on primary batch failure', async () => {
      mockSend.mockRejectedValueOnce(new Error('primary batch down')).mockResolvedValueOnce({
        SecretValues: [{ Name: prefixed('KEY_A'), SecretString: 'fallback-val' }],
        Errors: [],
      });

      const { getSecrets } = await import('./index.js');
      const secrets = await getSecrets(['KEY_A'] as const);

      expect(secrets.KEY_A).toBe('fallback-val');
      expect(mockSend).toHaveBeenCalledTimes(2);
    });

    it('chunks requests exceeding the 20-secret batch limit', async () => {
      const names = Array.from({ length: 25 }, (_, i) => `KEY_${i}`);

      mockSend
        .mockResolvedValueOnce({
          SecretValues: names
            .slice(0, 20)
            .map((n) => ({ Name: prefixed(n), SecretString: `val_${n}` })),
          Errors: [],
        })
        .mockResolvedValueOnce({
          SecretValues: names
            .slice(20)
            .map((n) => ({ Name: prefixed(n), SecretString: `val_${n}` })),
          Errors: [],
        });

      const { getSecrets } = await import('./index.js');
      const secrets = await getSecrets(names);

      expect(Object.keys(secrets)).toHaveLength(25);
      expect(secrets.KEY_0).toBe('val_KEY_0');
      expect(secrets.KEY_24).toBe('val_KEY_24');
      expect(mockSend).toHaveBeenCalledTimes(2);
    });

    it('uses cache and only batch-fetches uncached secrets', async () => {
      // Prime cache via getSecret
      mockSend.mockResolvedValueOnce({ SecretString: 'cached-val' });

      const { getSecret, getSecrets } = await import('./index.js');
      await getSecret('CACHED_ONE');

      // Now batch fetch — CACHED_ONE should come from cache, only NEW_ONE fetched
      mockSend.mockResolvedValueOnce({
        SecretValues: [{ Name: prefixed('NEW_ONE'), SecretString: 'new-val' }],
        Errors: [],
      });

      const secrets = await getSecrets(['CACHED_ONE', 'NEW_ONE'] as const);

      expect(secrets.CACHED_ONE).toBe('cached-val');
      expect(secrets.NEW_ONE).toBe('new-val');
      // 1 for getSecret + 1 batch for the uncached key
      expect(mockSend).toHaveBeenCalledTimes(2);
    });
  });
});

// -- Live suite --

describe.runIf(IS_LIVE)('Vault client (live)', () => {
  it('getSecret — fetches a known secret', { timeout: 30_000 }, async () => {
    const { getSecret } = await import('./index.js');
    const value = await getSecret('ZENDESK_TEST_SUBDOMAIN');

    expect(value).toBe('giga-58557');
  });

  it('getSecret — throws for nonexistent secret', { timeout: 30_000 }, async () => {
    const { getSecret } = await import('./index.js');
    await expect(getSecret('THIS_SECRET_DOES_NOT_EXIST_ABC123')).rejects.toThrow();
  });

  it('getSecrets — fetches multiple secrets in parallel', { timeout: 30_000 }, async () => {
    const { getSecrets } = await import('./index.js');
    const secrets = await getSecrets([
      'ZENDESK_TEST_SUBDOMAIN',
      'ZENDESK_TEST_OAUTH_TOKEN',
    ] as const);

    expect(secrets.ZENDESK_TEST_SUBDOMAIN).toBe('giga-58557');
    expect(secrets.ZENDESK_TEST_OAUTH_TOKEN).toBeTruthy();
  });

  it('getSecrets — propagates error if any secret is missing', { timeout: 30_000 }, async () => {
    const { getSecrets } = await import('./index.js');
    await expect(
      getSecrets(['ZENDESK_TEST_SUBDOMAIN', 'THIS_SECRET_DOES_NOT_EXIST_ABC123'] as const),
    ).rejects.toThrow();
  });
});
