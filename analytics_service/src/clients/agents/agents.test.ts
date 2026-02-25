import { describe, it, expect, vi, beforeEach } from 'vitest';

const IS_LIVE = process.env.LIVE_CLIENT_TESTS === 'true';

const mockFetch = vi.fn();

describe.skipIf(IS_LIVE)('Agents client (mocked)', () => {
  beforeEach(() => {
    vi.resetModules();
    vi.resetAllMocks();

    vi.doMock('src/clients/vault/index.js', () => {
      const secrets: Record<string, string> = {
        AGENTS_INTERNAL_URL: 'https://agents.test',
        BACKEND_TO_AGENTS_TOKEN: 'test-token',
      };
      return {
        getSecret: vi.fn().mockImplementation((name: string) => {
          return Promise.resolve(secrets[name] ?? `mock-${name}`);
        }),
        getSecrets: vi.fn().mockImplementation((names: string[]) => {
          return Promise.resolve(
            Object.fromEntries(names.map((n) => [n, secrets[n] ?? `mock-${n}`])),
          );
        }),
      };
    });

    vi.doMock('src/logger.js', () => ({
      logger: { info: vi.fn(), warn: vi.fn(), error: vi.fn() },
    }));

    vi.stubGlobal('fetch', mockFetch);
  });

  describe('fetchMapping', () => {
    it('returns parsed mapping on success', async () => {
      const mapping = { properties: { field1: { type: 'text' } } };
      mockFetch.mockResolvedValueOnce({
        ok: true,
        status: 200,
        text: () => Promise.resolve(JSON.stringify(mapping)),
      });

      const { fetchMapping } = await import('./index.js');
      const result = await fetchMapping('call');

      expect(result).toEqual(mapping);
      expect(mockFetch).toHaveBeenCalledWith(
        'https://agents.test/mapping/get_mapping?mapping_type=call',
        expect.objectContaining({
          method: 'GET',
          headers: expect.objectContaining({
            Authorization: 'Bearer test-token',
          }),
        }),
      );
    });

    it('throws on non-ok response', async () => {
      mockFetch.mockResolvedValueOnce({
        ok: false,
        status: 500,
        text: () => Promise.resolve('Internal Server Error'),
      });

      const { fetchMapping } = await import('./index.js');
      await expect(fetchMapping('call')).rejects.toThrow('Failed to fetch call mapping');
    });

    it('throws on invalid JSON', async () => {
      mockFetch.mockResolvedValueOnce({
        ok: true,
        status: 200,
        text: () => Promise.resolve('<<<not json>>>'),
      });

      const { fetchMapping } = await import('./index.js');
      await expect(fetchMapping('call')).rejects.toThrow(/returned invalid JSON/);
    });

    it('throws on non-object response', async () => {
      mockFetch.mockResolvedValueOnce({
        ok: true,
        status: 200,
        text: () => Promise.resolve('"just a string"'),
      });

      const { fetchMapping } = await import('./index.js');
      await expect(fetchMapping('call')).rejects.toThrow();
    });
  });
});

// -- Live suite --

describe.runIf(IS_LIVE)('Agents client (live)', () => {
  it('fetchMapping — returns a valid mapping for call', { timeout: 15_000 }, async () => {
    const { fetchMapping } = await import('./index.js');
    const result = await fetchMapping('call');

    expect(result).toBeDefined();
    expect(typeof result).toBe('object');
  });
});
