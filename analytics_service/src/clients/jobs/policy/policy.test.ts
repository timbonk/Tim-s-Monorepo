import { describe, it, expect, beforeEach } from 'vitest';
import { mockFetch, mockOkResponse, getRequestBody, setupJobsMocks } from '../testing.js';

describe('policy', () => {
  beforeEach(() => setupJobsMocks(mockFetch));

  describe('updatePolicy', () => {
    it('sends snake_case body and returns data', async () => {
      mockFetch.mockResolvedValueOnce(mockOkResponse({ job_id: 'j-1' }));

      const { updatePolicy } = await import('./policy.js');
      const result = await updatePolicy({
        agentId: 'agent-1',
        orgId: 'org-1',
        orgName: 'Test Org',
        agentType: 'chat',
        currentSystemPrompt: 'You are helpful.',
        oldPolicy: {
          id: 'p-old',
          hasPolicyChanges: false,
          scenarios: [],
          supportingDocs: [],
          rules: { name: 'rules', blocks: [] },
          brand: { name: 'brand', blocks: [] },
          overrides: { name: 'overrides', blocks: [] },
          diffs: [],
          newImports: [],
        },
        newPolicy: {
          id: 'p-new',
          hasPolicyChanges: true,
          scenarios: [{ name: 'scenario1', blocks: [{ type: 'paragraph' }] }],
          supportingDocs: [],
          rules: { name: 'rules', blocks: [] },
          brand: { name: 'brand', blocks: [] },
          overrides: { name: 'overrides', blocks: [] },
          diffs: [
            {
              oldBlockIds: ['b1'],
              newBlockIds: ['b2'],
              newMarkdown: '# Updated',
              file: 'rules.md',
              folder: 'policies',
            },
          ],
          newImports: [{ name: 'doc1', kind: 'supporting_docs', markdown: '# Doc' }],
        },
        variableStoreSchema: {},
        actions: [],
        executableCodeBlocks: [],
        sectionalConfigEnabled: false,
      });

      expect(result).toEqual({ job_id: 'j-1' });

      const body = getRequestBody();
      expect(body.agent_id).toBe('agent-1');
      expect(body.org_id).toBe('org-1');
      expect(body.old_policy.has_policy_changes).toBe(false);
      expect(body.new_policy.has_policy_changes).toBe(true);
      expect(body.new_policy.diffs[0].old_block_ids).toEqual(['b1']);
      expect(body.new_policy.new_imports[0].kind).toBe('supporting_docs');
      expect(body.sectional_config_enabled).toBe(false);
    });
  });
});
