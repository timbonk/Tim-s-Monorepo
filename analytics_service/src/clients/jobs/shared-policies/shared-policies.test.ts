import { describe, it, expect, beforeEach } from 'vitest';
import { mockFetch, mockOkResponse, getRequestBody, setupJobsMocks } from '../testing.js';

describe('shared-policies', () => {
  beforeEach(() => setupJobsMocks(mockFetch));

  describe('publishSharedPolicy', () => {
    it('sends correct payload', async () => {
      mockFetch.mockResolvedValueOnce(mockOkResponse({ job_id: 'j-pub' }));

      const { publishSharedPolicy } = await import('./shared-policies.js');
      await publishSharedPolicy({
        templateId: 'tmpl-1',
        versionId: 'v-1',
        orgId: 'org-1',
        policyType: 'rules',
        blocksSnapshot: { blocks: [] },
        runtimeConditionExpr: 'true',
      });

      const body = getRequestBody();
      expect(body.template_id).toBe('tmpl-1');
      expect(body.version_id).toBe('v-1');
      expect(body.policy_type).toBe('rules');
      expect(body.runtime_condition_expr).toBe('true');
    });

    it('defaults runtimeConditionExpr to empty string', async () => {
      mockFetch.mockResolvedValueOnce(mockOkResponse({ job_id: 'j-pub2' }));

      const { publishSharedPolicy } = await import('./shared-policies.js');
      await publishSharedPolicy({
        templateId: 't',
        versionId: 'v',
        orgId: 'o',
        policyType: 'brand',
        blocksSnapshot: {},
      });

      const body = getRequestBody();
      expect(body.runtime_condition_expr).toBe('');
    });
  });
});
