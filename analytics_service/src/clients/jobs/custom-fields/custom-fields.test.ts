import { describe, it, expect, beforeEach } from 'vitest';
import { mockFetch, mockOkResponse, getRequestBody, setupJobsMocks } from '../testing.js';

describe('custom-fields', () => {
  beforeEach(() => setupJobsMocks(mockFetch));

  describe('backfillCustomField', () => {
    it('sends snake_case custom field payload', async () => {
      mockFetch.mockResolvedValueOnce(mockOkResponse({ job_id: 'j-bf' }));

      const { backfillCustomField } = await import('./custom-fields.js');
      await backfillCustomField({
        orgId: 'org-1',
        ticketMedium: 'chat',
        ticketIds: ['t1', 't2'],
        customField: {
          id: 'cf-1',
          name: 'Sentiment',
          description: 'Customer sentiment',
          fieldType: 'selector',
          options: ['positive', 'negative', 'neutral'],
          isPremium: true,
          premiumSystemPrompt: 'Analyze sentiment.',
          isMessageLevel: false,
        },
        overwrite: false,
        dryRun: true,
      });

      const body = getRequestBody();
      expect(body.org_id).toBe('org-1');
      expect(body.ticket_medium).toBe('chat');
      expect(body.overwrite).toBe(false);
      expect(body.dry_run).toBe(true);

      const cf = body.custom_field;
      expect(cf.id).toBe('cf-1');
      expect(cf.field_type).toBe('selector');
      expect(cf.is_premium).toBe(true);
      expect(cf.premium_system_prompt).toBe('Analyze sentiment.');
      expect(cf.is_message_level).toBe(false);
    });

    it('defaults overwrite to true and dryRun to false', async () => {
      mockFetch.mockResolvedValueOnce(mockOkResponse({ job_id: 'j-bf2' }));

      const { backfillCustomField } = await import('./custom-fields.js');
      await backfillCustomField({
        orgId: 'org-1',
        ticketMedium: 'chat',
        ticketIds: ['t1'],
        customField: {
          id: 'cf-2',
          name: 'Topic',
          description: 'Topic field',
          fieldType: 'string',
        },
      });

      const body = getRequestBody();
      expect(body.overwrite).toBe(true);
      expect(body.dry_run).toBe(false);
    });
  });
});
