import { vi } from 'vitest';
import type { Mock } from 'vitest';

export const mockFetch = vi.fn();

export const mockOkResponse = (body: Record<string, unknown>) => ({
  ok: true,
  status: 200,
  text: () => Promise.resolve(JSON.stringify(body)),
});

export const mockErrorResponse = (status: number, body: string) => ({
  ok: false,
  status,
  text: () => Promise.resolve(body),
});

export const getRequestBody = (mock: Mock = mockFetch): Record<string, any> => {
  const call = mock.mock.calls[0];
  if (call == null || call[1] == null)
    throw new Error('expected fetch to have been called with options');
  return JSON.parse(call[1].body);
};

export const setupJobsMocks = (mock: Mock = mockFetch): void => {
  vi.resetModules();
  vi.resetAllMocks();

  vi.doMock('src/clients/vault/index.js', () => {
    const secrets: Record<string, string> = {
      JOBS_URL: 'https://jobs.test',
      JOBS_API_TOKEN: 'test-token',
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

  vi.stubGlobal('fetch', mock);
};
