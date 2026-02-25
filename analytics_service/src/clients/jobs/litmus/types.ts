export interface TestCaseAssignmentIface {
  variableStoreOverrides: Record<string, unknown>;
  initializationValues: Record<string, unknown>;
  realToolAllowList: string[];
  runInitializationCode: boolean;
}

export interface TestCaseMessageIface {
  role: string;
  content: string;
  variableStore?: Record<string, unknown>;
}

export interface TestCaseIface {
  id: string;
  description: string;
  sampleConversation: TestCaseMessageIface[];
  whenToFail: string[];
  maxSteps: number;
  simulationsPerRun: number;
  userScenarioGuide: string;
  metadata: Record<string, unknown>;
  assignment: TestCaseAssignmentIface;
}

export interface RunTestsArgsIface {
  agentConfig: Record<string, unknown>;
  testCases: TestCaseIface[];
  agentTemplateId: string;
  agentId: string;
  testSuiteRunId: string;
}

export interface RunTestsErrorResponseIface {
  error: string;
  status_code: number;
}
