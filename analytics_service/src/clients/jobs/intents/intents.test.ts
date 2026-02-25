import { describe, it, expect, beforeEach } from 'vitest';
import { mockFetch, mockOkResponse, getRequestBody, setupJobsMocks } from '../testing.js';

describe('intents', () => {
  beforeEach(() => setupJobsMocks(mockFetch));

  describe('generateSubintents', () => {
    it('sends snake_case body', async () => {
      mockFetch.mockResolvedValueOnce(mockOkResponse({ job_id: 'j-intents' }));

      const { generateSubintents } = await import('./intents.js');
      await generateSubintents({
        orgId: 'org-1',
        ticketMedium: 'call',
        level: 2,
        daysBack: 30,
        sampleLimit: 500,
        minClusterFraction: 0.05,
        maxChildrenPerNode: 10,
      });

      const body = getRequestBody();
      expect(body.org_id).toBe('org-1');
      expect(body.ticket_medium).toBe('call');
      expect(body.days_back).toBe(30);
      expect(body.sample_limit).toBe(500);
      expect(body.min_cluster_fraction).toBe(0.05);
      expect(body.max_children_per_node).toBe(10);
    });
  });
});
