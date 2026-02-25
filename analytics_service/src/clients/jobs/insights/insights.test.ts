import { describe, it, expect, beforeEach } from 'vitest';
import {
  mockFetch,
  mockOkResponse,
  mockErrorResponse,
  getRequestBody,
  setupJobsMocks,
} from '../testing.js';

describe('insights', () => {
  beforeEach(() => setupJobsMocks(mockFetch));

  describe('createInsightRun', () => {
    it('sends required fields as snake_case', async () => {
      mockFetch.mockResolvedValueOnce(mockOkResponse({ job_id: 'j-insight' }));

      const { createInsightRun } = await import('./insights.js');
      await createInsightRun({
        id: 'run-1',
        orgId: 'org-1',
        name: 'My Run',
        description: 'Test run',
        ticketMedium: 'chat',
        sampleSize: 100,
        runPeriod: 'weekly',
        summarizationPrompt: 'Summarize this.',
        objective: 'Find issues',
      });

      const body = getRequestBody();
      expect(body.org_id).toBe('org-1');
      expect(body.ticket_medium).toBe('chat');
      expect(body.sample_size).toBe(100);
      expect(body.run_period).toBe('weekly');
      expect(body.is_amazon_connect).toBe(false);
    });

    it('includes optional fields when provided', async () => {
      mockFetch.mockResolvedValueOnce(mockOkResponse({ job_id: 'j-2' }));

      const { createInsightRun } = await import('./insights.js');
      await createInsightRun({
        id: 'run-2',
        orgId: 'org-1',
        name: 'Run',
        ticketMedium: 'chat',
        sampleSize: 50,
        runPeriod: 'daily',
        summarizationPrompt: 'Sum.',
        objective: 'Obj.',
        description: 'A description',
        ticketFilterConfig: { status: 'open' },
        clusterConfig: { enabled: true },
        agentTemplateId: 'tmpl-1',
        startDateOverride: '2024-01-01',
      });

      const body = getRequestBody();
      expect(body.description).toBe('A description');
      expect(body.ticket_filter_config).toEqual({ status: 'open' });
      expect(body.cluster_config).toEqual({ enabled: true });
      expect(body.agent_template_id).toBe('tmpl-1');
      expect(body.start_date_override).toBe('2024-01-01');
    });

    it('throws on failure', async () => {
      mockFetch.mockResolvedValueOnce(mockErrorResponse(400, 'bad request'));

      const { createInsightRun } = await import('./insights.js');
      await expect(
        createInsightRun({
          id: 'x',
          orgId: 'org-1',
          name: 'X',
          description: 'x',
          ticketMedium: 'chat',
          sampleSize: 1,
          runPeriod: 'daily',
          summarizationPrompt: 'x',
          objective: 'x',
        }),
      ).rejects.toThrow('Failed to queue insight run');
    });
  });

  describe('postInsightsPreview', () => {
    it('sends snake_case body', async () => {
      mockFetch.mockResolvedValueOnce(mockOkResponse({ job_id: 'j-preview' }));

      const { postInsightsPreview } = await import('./insights.js');
      await postInsightsPreview({
        orgId: 'org-1',
        runId: 'run-1',
        insightId: 'ins-1',
        ticketMedium: 'email',
        summarizationPrompt: 'Sum.',
        objective: 'Obj.',
        improvementDirection: 'up',
        clusterConfig: { k: 5 },
        ticketIds: ['t1', 't2'],
        intent: 'billing',
        subIntents: ['refund', 'dispute'],
        isAmazonConnect: false,
      });

      const body = getRequestBody();
      expect(body.org_id).toBe('org-1');
      expect(body.run_id).toBe('run-1');
      expect(body.insight_id).toBe('ins-1');
      expect(body.improvement_direction).toBe('up');
      expect(body.sub_intents).toEqual(['refund', 'dispute']);
      expect(body.is_amazon_connect).toBe(false);
    });
  });
});
