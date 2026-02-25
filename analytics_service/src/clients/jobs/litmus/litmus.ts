import { logger } from 'src/logger.js';
import * as Util from 'src/util/index.js';
import { jobsRequest } from '../utils.js';
import { JobQueuedResponseSchema } from '../schemas.js';
import type { JobQueuedResponseIface } from '../schemas.js';
import type { RunTestsErrorResponseIface, RunTestsArgsIface, TestCaseIface } from './types.js';

const mapTestCase = (tc: TestCaseIface): Record<string, unknown> => ({
  id: tc.id,
  description: tc.description,
  sample_conversation: tc.sampleConversation.map((m) => {
    const msg: Record<string, unknown> = { role: m.role, content: m.content };
    if (m.variableStore != null) msg['variable_store'] = m.variableStore;
    return msg;
  }),
  when_to_fail: tc.whenToFail,
  max_steps: tc.maxSteps,
  simulations_per_run: tc.simulationsPerRun,
  user_scenario_guide: tc.userScenarioGuide,
  metadata: tc.metadata,
  assignment: {
    variable_store_overrides: tc.assignment.variableStoreOverrides,
    initialization_values: tc.assignment.initializationValues,
    real_tool_allow_list: tc.assignment.realToolAllowList,
    run_initialization_code: tc.assignment.runInitializationCode,
  },
});

export const runTests = async (
  args: RunTestsArgsIface,
): Promise<JobQueuedResponseIface | RunTestsErrorResponseIface> => {
  const body = {
    agent_config: args.agentConfig,
    test_cases: args.testCases.map(mapTestCase),
    agent_template_id: args.agentTemplateId,
    agent_id: args.agentId,
    test_suite_run_id: args.testSuiteRunId,
  };

  const { ok, status, rawData } = await jobsRequest({
    path: '/litmus/run_tests',
    method: 'POST',
    body,
  });

  if (!ok) {
    logger.error(`Failed to queue tests, status: ${status}, response: ${rawData}`);
    return { error: `Failed to schedule tests: ${rawData}`, status_code: status };
  }

  logger.info('Successfully queued tests');
  const json = Util.Json.parseJsonResponse(rawData, 'run_tests');
  return JobQueuedResponseSchema.parse(json);
};
