import { describe, it, expect } from 'vitest';

const IS_LIVE = process.env.LIVE_CLIENT_TESTS === 'true';

describe.runIf(IS_LIVE)('Jobs client (live)', () => {
  it('getJobStatus — returns FAILED for a nonexistent job', { timeout: 15_000 }, async () => {
    const { getJobStatus } = await import('./job-status.js');

    // A bogus UUID is not a valid Modal function call ID, so the service
    // catches the exception and returns FAILED.
    const result = await getJobStatus('00000000-0000-0000-0000-000000000000');
    expect(result.status).toBe('FAILED');
  });
});
