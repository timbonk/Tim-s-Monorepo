import { describe, it, expect, beforeEach } from 'vitest';
import {
  mockFetch,
  mockOkResponse,
  mockErrorResponse,
  getRequestBody,
  setupJobsMocks,
} from '../testing.js';

describe('litmus', () => {
  beforeEach(() => setupJobsMocks(mockFetch));

  describe('runTests', () => {
    it('sends snake_case body with mapped test cases', async () => {
      mockFetch.mockResolvedValueOnce(mockOkResponse({ job_id: 'j-test' }));

      const { runTests } = await import('./litmus.js');
      const result = await runTests({
        agentConfig: { model: 'gpt-4' },
        testCases: [
          {
            id: 'tc-1',
            description: 'Test greeting',
            sampleConversation: [
              { role: 'user', content: 'Hello' },
              { role: 'assistant', content: 'Hi there', variableStore: { name: 'test' } },
            ],
            whenToFail: ['Agent is rude'],
            maxSteps: 10,
            simulationsPerRun: 3,
            userScenarioGuide: 'Be polite',
            metadata: { tag: 'greeting' },
            assignment: {
              variableStoreOverrides: { key: 'val' },
              initializationValues: {},
              realToolAllowList: ['search'],
              runInitializationCode: false,
            },
          },
        ],
        agentTemplateId: 'tmpl-1',
        agentId: 'agent-1',
        testSuiteRunId: 'run-1',
      });

      expect(result).toEqual({ job_id: 'j-test' });

      const body = getRequestBody();
      expect(body.agent_config).toEqual({ model: 'gpt-4' });
      expect(body.agent_template_id).toBe('tmpl-1');
      expect(body.agent_id).toBe('agent-1');
      expect(body.test_suite_run_id).toBe('run-1');

      const tc = body.test_cases[0];
      expect(tc.when_to_fail).toEqual(['Agent is rude']);
      expect(tc.max_steps).toBe(10);
      expect(tc.simulations_per_run).toBe(3);
      expect(tc.user_scenario_guide).toBe('Be polite');
      expect(tc.sample_conversation[1].variable_store).toEqual({ name: 'test' });
      expect(tc.assignment.variable_store_overrides).toEqual({ key: 'val' });
      expect(tc.assignment.real_tool_allow_list).toEqual(['search']);
      expect(tc.assignment.run_initialization_code).toBe(false);
    });

    it('returns error object on non-ok response', async () => {
      mockFetch.mockResolvedValueOnce(mockErrorResponse(500, '{"detail":"boom"}'));

      const { runTests } = await import('./litmus.js');
      const result = await runTests({
        agentConfig: {},
        testCases: [],
        agentTemplateId: 'tmpl-1',
        agentId: 'agent-1',
        testSuiteRunId: 'run-1',
      });

      expect('error' in result && result.error).toContain('Failed to schedule tests');
      expect('status_code' in result && result.status_code).toBe(500);
    });
  });
});
