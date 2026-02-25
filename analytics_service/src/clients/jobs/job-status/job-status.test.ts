import { describe, it, expect, beforeEach } from 'vitest';
import { mockFetch, mockOkResponse, mockErrorResponse, setupJobsMocks } from '../testing.js';

describe('job-status', () => {
  beforeEach(() => setupJobsMocks(mockFetch));

  describe('getJobStatus', () => {
    it('returns parsed status on success', async () => {
      const responseBody = { status: 'COMPLETED', message: 'done', summary: { count: 5 } };
      mockFetch.mockResolvedValueOnce(mockOkResponse(responseBody));

      const { getJobStatus } = await import('./job-status.js');
      const result = await getJobStatus('job-123');

      expect(result).toEqual(responseBody);
      expect(mockFetch).toHaveBeenCalledWith(
        'https://jobs.test/job/job-123',
        expect.objectContaining({ method: 'GET' }),
      );
    });

    it('returns NOT_FOUND status on 404', async () => {
      const notFoundBody = { status: 'NOT_FOUND', message: 'Job result not found', summary: null };
      mockFetch.mockResolvedValueOnce(mockErrorResponse(404, JSON.stringify(notFoundBody)));

      const { getJobStatus } = await import('./job-status.js');
      const result = await getJobStatus('bad-id');

      expect(result.status).toBe('NOT_FOUND');
      expect(result.summary).toBeNull();
    });

    it('throws on unparseable response', async () => {
      mockFetch.mockResolvedValueOnce(mockErrorResponse(502, 'Bad Gateway'));

      const { getJobStatus } = await import('./job-status.js');
      await expect(getJobStatus('bad-id')).rejects.toThrow('get_job_status returned invalid JSON');
    });
  });

  describe('cancelJob', () => {
    it('returns true on 200', async () => {
      mockFetch.mockResolvedValueOnce({ ok: true, status: 200, text: () => Promise.resolve('') });

      const { cancelJob } = await import('./job-status.js');
      const result = await cancelJob('job-1');

      expect(result).toBe(true);
      expect(mockFetch).toHaveBeenCalledWith(
        'https://jobs.test/jobs/cancel/job-1',
        expect.objectContaining({ method: 'POST' }),
      );
    });

    it('returns false on non-200', async () => {
      mockFetch.mockResolvedValueOnce({ ok: false, status: 404, text: () => Promise.resolve('') });

      const { cancelJob } = await import('./job-status.js');
      const result = await cancelJob('bad-id');

      expect(result).toBe(false);
    });

    it('returns false on network error', async () => {
      mockFetch.mockRejectedValueOnce(new Error('ECONNREFUSED'));

      const { cancelJob } = await import('./job-status.js');
      const result = await cancelJob('job-1');

      expect(result).toBe(false);
    });
  });
});
