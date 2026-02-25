import { ConnectionDetails } from './detail/components/side-windows/voice-chat/voice-chat';
import {
  TestResult,
  TestSuiteRun,
  AgentType,
  Agent,
  GetAgentTemplatesResponse,
  AgentFilter,
  TestCase,
  CreateTestCase,
  UpdateTestCase,
  AgentVoicesFilter,
  AgentVoice,
  Experiment,
  GetExperimentsResponse,
  RunCodeBlockResponse,
  OpenAIMessage,
  AgentVersionsResponse,
  DiffSection,
  ImportItemKind,
  BlockNote,
  ChangeLog,
  PaginatedChangeLogs,
  Channel,
  RunRegressionRequest,
  PostConversationSource,
  ModelConfig,
  LLMOptions,
  GetSTTLanguageSupportResponse,
} from './types';
import { SERVER_ROUTES } from '@/app/routes';
import { API_PREFIX } from '@/config';
import { DEFAULT_AGENTS_TABLE_FILTER } from './constants';
import { getAuthHeaders } from '@/lib/api-headers';
import { normalizeModelConfig } from './utils';

// Sanitize the agent payload for update calls.
// - When a shared code reference is attached for post-conversation code,
//   omit inline `post_conversation_code` and any staged value for it.
const sanitizeAgentForUpdate = (
  agent: Agent,
  fullName: string,
  isAutoSave: boolean,
  channel?: Channel,
) => {
  const common = {
    full_name: fullName,
    is_auto_save: isAutoSave,
    ...(channel ? { channel } : {}),
  };

  // Normalize llm_model to ModelConfig format for backend
  const modelConfig = normalizeModelConfig(agent.llm_model) ?? {
    // Default fallback - should not happen in practice
    model: LLMOptions.GPT_4O,
    reasoning_effort: null,
    verbosity: null,
  };

  const sanitizedAgent = {
    ...agent,
    llm_model: modelConfig,
    ...common,
  };

  if (agent.post_conversation_source === PostConversationSource.REF) {
    const { post_conversation_code: _omitTop, staged_changes, ...restAgent } = sanitizedAgent;
    const sanitizedStaged =
      staged_changes && 'post_conversation_code' in staged_changes
        ? (({ post_conversation_code: _omitNested, ...rest }) => rest)(staged_changes)
        : staged_changes;
    return {
      ...restAgent,
      ...(sanitizedStaged !== undefined ? { staged_changes: sanitizedStaged } : {}),
    };
  }

  return sanitizedAgent;
};

export const getLitmusTestResults = async (
  accessToken: string,
  agentId: string,
): Promise<TestResult[]> => {
  const headers = getAuthHeaders({ accessToken: accessToken });

  const params = new URLSearchParams({
    agent_id: agentId,
  });

  const response = await fetch(`${SERVER_ROUTES.AGENTS.GET_TEST_RESULTS}?${params.toString()}`, {
    headers,
  });
  const data = await response.json();
  return data;
};

export const uploadImage = async (accessToken: string, file: File): Promise<string | null> => {
  const formData = new FormData();
  formData.append('file', file);

  try {
    const response = await fetch(`${API_PREFIX}/workflows/upload_image`, {
      method: 'POST',
      headers: getAuthHeaders({ accessToken: accessToken, contentType: '' }),
      body: formData,
    });

    if (response.ok) {
      const data = await response.json();

      return data.file_url;
    }
    return null;
  } catch (error) {
    console.error('Error uploading image:', error);
    return null;
  }
};

export const getAllAgentTemplates = async (
  accessToken: string,
  filter: AgentFilter = DEFAULT_AGENTS_TABLE_FILTER,
): Promise<GetAgentTemplatesResponse> => {
  const headers = getAuthHeaders({ accessToken: accessToken });

  const response = await fetch(SERVER_ROUTES.AGENTS.GET_ALL_TEMPLATES, {
    method: 'POST',
    headers,
    body: JSON.stringify(filter),
  });

  const data = await response.json();
  return data;
};

export const getAgent = async (
  accessToken: string,
  agent_id: string,
  is_dev_mode: boolean,
  channel?: Channel,
): Promise<Agent | null> => {
  const headers = getAuthHeaders({ accessToken: accessToken });

  const body: { agent_id: string; is_dev_mode: boolean; channel?: Channel } = {
    agent_id,
    is_dev_mode,
    ...(channel ? { channel } : {}),
  };

  const response = await fetch(SERVER_ROUTES.AGENTS.GET_AGENT, {
    method: 'POST',
    headers,
    body: JSON.stringify(body),
  });

  if (!response.ok) {
    return null;
  }

  const data = await response.json();
  return data;
};

interface CreateAgentArgsIface {
  accessToken: string;
  agent_type: AgentType;
  name: string;
  fullName: string;
  description: string;
  documents?: File[];
  teamId?: string;
}

export const createAgent = async (args: CreateAgentArgsIface): Promise<Agent> => {
  const { accessToken, agent_type, name, fullName, description, documents, teamId } = {
    documents: [],
    ...args,
  };
  const controller = new AbortController();
  const timeoutId = setTimeout(() => controller.abort(), 5 * 60 * 1000); // 5 minutes

  let fetchOptions: RequestInit;
  if (documents.length > 0) {
    const formData = new FormData();
    formData.append('agent_type', agent_type as unknown as string);
    formData.append('name', name);
    formData.append('full_name', fullName);
    formData.append('description', description);
    if (teamId) {
      formData.append('team_id', teamId);
    }
    documents.forEach((file) => formData.append('documents', file));

    fetchOptions = {
      method: 'POST',
      headers: getAuthHeaders({
        accessToken: accessToken,
        contentType: '',
        teamId: teamId,
      }),
      body: formData,
      signal: controller.signal,
    };
  } else {
    fetchOptions = {
      method: 'POST',
      headers: getAuthHeaders({ accessToken: accessToken, teamId: teamId }),
      body: JSON.stringify({
        agent_type,
        name,
        full_name: fullName,
        description,
        team_id: teamId,
      }),
      signal: controller.signal,
    };
  }

  const response = await fetch(SERVER_ROUTES.AGENTS.CREATE_TEMPLATE, fetchOptions);

  clearTimeout(timeoutId);

  if (!response.ok) {
    // This actually contains the error message
    const errorData = await response.json();
    throw new Error(errorData.error || 'Failed to create agent');
  }

  const data = await response.json();
  return data;
};

export const deleteAgent = async (
  accessToken: string,
  agent_template_id: string,
  teamId?: string,
): Promise<void> => {
  const headers = getAuthHeaders({ accessToken: accessToken, teamId: teamId });

  const response = await fetch(SERVER_ROUTES.AGENTS.DELETE, {
    method: 'POST',
    headers,
    body: JSON.stringify({ agent_template_id, ...(teamId ? { team_id: teamId } : {}) }),
  });

  if (!response.ok) {
    throw new Error('Failed to delete agent');
  }
};

export const updateAgent = async (
  accessToken: string,
  fullName: string,
  agent: Agent,
  isAutoSave: boolean,
  channel?: Channel,
): Promise<Agent> => {
  const headers = getAuthHeaders({ accessToken: accessToken });

  const response = await fetch(SERVER_ROUTES.AGENTS.UPDATE, {
    method: 'POST',
    headers,
    body: JSON.stringify(sanitizeAgentForUpdate(agent, fullName, isAutoSave, channel)),
  });

  if (!response.ok) {
    const errorData = await response.json();
    throw new Error(errorData.error);
  }

  const data = await response.json();
  return data;
};

interface GetAgentVersionsArgsIface {
  accessToken: string;
  agent_template_id: string;
  page?: number;
  include_ticket_counts?: boolean;
  ticket_medium?: string;
}

export const getAgentVersions = async (
  args: GetAgentVersionsArgsIface,
): Promise<AgentVersionsResponse> => {
  const { accessToken, agent_template_id, page, include_ticket_counts, ticket_medium } = {
    page: 1,
    include_ticket_counts: false,
    ...args,
  };
  const headers = getAuthHeaders({ accessToken: accessToken });

  const body: any = {
    agent_template_id,
    page,
    include_ticket_counts,
  };

  // Only include ticket_medium if provided
  if (ticket_medium) {
    body.ticket_medium = ticket_medium;
  }

  const response = await fetch(SERVER_ROUTES.AGENTS.GET_ALL_AGENTS_FOR_TEMPLATE, {
    method: 'POST',
    headers,
    body: JSON.stringify(body),
  });

  const data = await response.json();
  return data;
};

export const createNewAgentVersion = async (
  accessToken: string,
  agent_id: string,
  commitMessage?: string,
): Promise<Agent> => {
  const headers = getAuthHeaders({ accessToken: accessToken });

  const response = await fetch(SERVER_ROUTES.AGENTS.CREATE_VERSION, {
    method: 'POST',
    headers,
    body: JSON.stringify({
      agent_id,
      ...(commitMessage ? { commit_message: commitMessage } : {}),
    }),
  });

  if (!response.ok) {
    throw new Error('Failed to create new version');
  }

  const data = await response.json();
  return data;
};

export const copyAgentToDraft = async (
  accessToken: string,
  agent_id: string,
  fullName: string,
): Promise<Agent> => {
  const headers = getAuthHeaders({ accessToken: accessToken });

  const response = await fetch(SERVER_ROUTES.AGENTS.COPY_AGENT_TO_DRAFT, {
    method: 'POST',
    headers,
    body: JSON.stringify({ agent_id, full_name: fullName }),
  });

  if (!response.ok) {
    throw new Error('Failed to create new draft agent');
  }

  const data = await response.json();
  return data;
};

export const createNewAgentVersionAndMakeLive = async (
  accessToken: string,
  agent_id: string,
  fullName: string,
  is_make_live: boolean,
  commitMessage?: string,
): Promise<Agent> => {
  const headers = getAuthHeaders({ accessToken: accessToken });

  const response = await fetch(SERVER_ROUTES.AGENTS.CREATE_NEW_VERSION, {
    method: 'POST',
    headers,
    body: JSON.stringify({
      agent_id,
      full_name: fullName,
      is_make_live,
      ...(commitMessage ? { commit_message: commitMessage } : {}),
    }),
  });

  if (!response.ok) {
    throw new Error('Failed to create new version');
  }

  const data = await response.json();
  return data;
};

export const publishAgent = async (
  accessToken: string,
  agent_id: string,
  fullName: string,
): Promise<Agent> => {
  const headers = getAuthHeaders({ accessToken: accessToken });

  const response = await fetch(SERVER_ROUTES.AGENTS.MAKE_AGENT_LIVE, {
    method: 'POST',
    headers,
    body: JSON.stringify({
      agent_id,
      full_name: fullName,
    }),
  });

  if (!response.ok) {
    throw new Error('Failed to publish agent');
  }

  const data = await response.json();
  return data;
};

export const addApproval = async (
  accessToken: string,
  agent_id: string,
  fullName: string,
): Promise<Agent> => {
  const headers = getAuthHeaders({ accessToken: accessToken });

  const response = await fetch(SERVER_ROUTES.AGENTS.ADD_APPROVAL, {
    method: 'POST',
    headers,
    body: JSON.stringify({
      agent_id,
      full_name: fullName,
    }),
  });

  if (!response.ok) {
    const errorData = await response.json();
    throw new Error(errorData.error || 'Failed to add approval');
  }

  const data = await response.json();
  return data;
};

export const removeApproval = async (accessToken: string, agent_id: string): Promise<Agent> => {
  const headers = getAuthHeaders({ accessToken: accessToken });

  const response = await fetch(SERVER_ROUTES.AGENTS.REMOVE_APPROVAL, {
    method: 'POST',
    headers,
    body: JSON.stringify({
      agent_id,
    }),
  });

  if (!response.ok) {
    const errorData = await response.json();
    throw new Error(errorData.error || 'Failed to remove approval');
  }

  const data = await response.json();
  return data;
};

export const requestApproval = async (
  accessToken: string,
  agent_id: string,
  fullName: string,
): Promise<Agent> => {
  const headers = getAuthHeaders({ accessToken: accessToken });

  const response = await fetch(SERVER_ROUTES.AGENTS.REQUEST_APPROVAL, {
    method: 'POST',
    headers,
    body: JSON.stringify({
      agent_id,
      full_name: fullName,
    }),
  });

  if (!response.ok) {
    const errorData = await response.json();
    throw new Error(errorData.error || 'Failed to request approval');
  }

  const data = await response.json();
  return data;
};

export const resetApproval = async (accessToken: string, agent_id: string): Promise<Agent> => {
  const headers = getAuthHeaders({ accessToken: accessToken });

  const response = await fetch(SERVER_ROUTES.AGENTS.RESET_APPROVALS, {
    method: 'POST',
    headers,
    body: JSON.stringify({
      agent_id,
    }),
  });

  if (!response.ok) {
    const errorData = await response.json();
    throw new Error(errorData.error || 'Failed to reset approval');
  }

  const data = await response.json();
  return data;
};

export const getLatestAgent = async (
  accessToken: string,
  agent_template_id: string,
): Promise<Agent> => {
  const headers = getAuthHeaders({ accessToken: accessToken });

  const response = await fetch(SERVER_ROUTES.AGENTS.GET_LATEST_AGENT, {
    method: 'POST',
    headers,
    body: JSON.stringify({ agent_template_id }),
  });

  const data = await response.json();
  return data;
};

export const getRoomId = async (
  accessToken: string,
  agent_id: string,
  initialization_values?: Record<string, any>,
): Promise<ConnectionDetails | null> => {
  try {
    const params = new URLSearchParams({
      agent_id: agent_id,
    });

    if (initialization_values) {
      params.append('initialization_values', JSON.stringify(initialization_values));
    }

    const response = await fetch(`${SERVER_ROUTES.AGENTS.GET_ROOM_ID}?${params.toString()}`, {
      method: 'GET',
      headers: getAuthHeaders({ accessToken: accessToken }),
    });
    const connectionDetailsData = await response.json();
    return connectionDetailsData;
  } catch (error) {
    console.error('Error getting room id:', error);
    return null;
  }
};

export const getSTTLanguageSupport = async (
  accessToken: string,
): Promise<GetSTTLanguageSupportResponse | null> => {
  try {
    const response = await fetch(SERVER_ROUTES.AGENTS.GET_STT_LANGUAGE_SUPPORT, {
      method: 'GET',
      headers: getAuthHeaders({ accessToken: accessToken }),
    });

    if (!response.ok) {
      console.error('Error fetching STT language support');
      return null;
    }

    const data = await response.json();
    return data;
  } catch (error) {
    console.error('Error fetching STT language support:', error);
    return null;
  }
};

interface GetLitmusTestCasesArgsIface {
  accessToken: string;
  agentId: string;
  limit?: number;
  offset?: number;
}

export const getLitmusTestCases = async (args: GetLitmusTestCasesArgsIface) => {
  const { accessToken, agentId, limit, offset } = args;
  try {
    const params = new URLSearchParams({ agent_id: agentId });
    if (typeof limit === 'number') params.append('limit', String(limit));
    if (typeof offset === 'number') params.append('offset', String(offset));
    const response = await fetch(`${SERVER_ROUTES.AGENTS.GET_TEST_CASES}?${params.toString()}`, {
      method: 'GET',
      headers: getAuthHeaders({ accessToken: accessToken }),
    });

    if (!response.ok) {
      const error = await response.json();
      throw new Error(error.message || 'Failed to fetch litmus test cases');
    }

    const data = await response.json();
    return data;
  } catch (error) {
    console.error('Error in getLitmusTestCases:', error);
    throw error;
  }
};

interface RunLitmusTestsArgsIface {
  accessToken: string;
  agentId: string;
  testCaseIds: string[];
  runInitializationCode?: boolean;
  channel?: Channel;
}

export const runLitmusTests = async (args: RunLitmusTestsArgsIface) => {
  const { accessToken, agentId, testCaseIds, runInitializationCode, channel } = args;
  try {
    const response = await fetch(SERVER_ROUTES.AGENTS.RUN_TESTS, {
      method: 'POST',
      headers: getAuthHeaders({ accessToken: accessToken }),
      body: JSON.stringify({
        agent_id: agentId,
        test_case_ids: testCaseIds,
        ...(typeof runInitializationCode === 'boolean'
          ? { run_initialization_code: runInitializationCode }
          : {}),
        ...(channel ? { channel } : {}),
      }),
    });

    if (!response.ok) {
      const error = await response.json();
      throw new Error(error.error || 'Failed to run tests');
    }

    const data = await response.json();
    return data;
  } catch (error) {
    console.error('Error running litmus tests:', error);
    throw error;
  }
};

export const updateTestCase = async (
  accessToken: string,
  templateId: string,
  updatedTestCase: UpdateTestCase,
) => {
  try {
    const response = await fetch(SERVER_ROUTES.AGENTS.UPDATE_TEST_CASE, {
      method: 'POST',
      headers: getAuthHeaders({ accessToken: accessToken }),
      body: JSON.stringify({
        template_id: templateId,
        updated_test_case: updatedTestCase,
      }),
    });

    if (!response.ok) {
      const error = await response.json();
      throw new Error(error.error || 'Failed to update test case');
    }

    const data = await response.json();
    return data;
  } catch (error) {
    console.error('Error updating test case:', error);
    throw error;
  }
};

/**
 * Publish a test case draft as a new immutable version.
 * The draft remains unchanged for continued editing.
 */
export const publishTestCase = async (
  accessToken: string,
  templateId: string,
): Promise<{
  success: boolean;
  test_case_id: string;
  template_id: string;
  version: number;
  message: string;
}> => {
  try {
    const response = await fetch(SERVER_ROUTES.AGENTS.PUBLISH_TEST_CASE, {
      method: 'POST',
      headers: getAuthHeaders({ accessToken: accessToken }),
      body: JSON.stringify({
        template_id: templateId,
      }),
    });

    if (!response.ok) {
      const error = await response.json();
      throw new Error(error.error || 'Failed to publish test case');
    }

    return await response.json();
  } catch (error) {
    console.error('Error publishing test case:', error);
    throw error;
  }
};

export const deleteTestResults = async (
  accessToken: string,
  testResultIds: string | string[],
): Promise<void> => {
  // Convert single ID to array if needed
  const ids = Array.isArray(testResultIds) ? testResultIds : [testResultIds];

  try {
    const response = await fetch(SERVER_ROUTES.AGENTS.DELETE_TEST_RESULTS, {
      method: 'DELETE',
      headers: getAuthHeaders({ accessToken: accessToken }),
      body: JSON.stringify({
        test_result_ids: ids,
      }),
    });

    if (!response.ok) {
      const error = await response.json();
      throw new Error(error.error || 'Failed to delete test results');
    }
  } catch (error) {
    console.error('Error deleting test results:', error);
    throw error;
  }
};

export const deleteTestCase = async (accessToken: string, testCaseId: string): Promise<void> => {
  try {
    const response = await fetch(SERVER_ROUTES.AGENTS.DELETE_TEST_CASE, {
      method: 'DELETE',
      headers: getAuthHeaders({ accessToken: accessToken }),
      body: JSON.stringify({
        test_case_id: testCaseId,
      }),
    });

    if (!response.ok) {
      const error = await response.json();
      throw new Error(error.error || 'Failed to delete test case');
    }
  } catch (error) {
    console.error('Error deleting test case:', error);
    throw error;
  }
};

export const copyTestCases = async (
  accessToken: string,
  sourceTemplateId: string,
  destinationTemplateId: string,
  testCaseIds: string[],
): Promise<{
  success: boolean;
  copied_test_cases: Array<{ original_id: string; new_id: string }>;
  message: string;
}> => {
  try {
    const response = await fetch(SERVER_ROUTES.AGENTS.COPY_TEST_CASES, {
      method: 'POST',
      headers: getAuthHeaders({ accessToken: accessToken }),
      body: JSON.stringify({
        source_template_id: sourceTemplateId,
        destination_template_id: destinationTemplateId,
        test_case_ids: testCaseIds,
      }),
    });

    if (!response.ok) {
      const error = await response.json();
      throw new Error(error.error || 'Failed to copy test cases');
    }

    return await response.json();
  } catch (error) {
    console.error('Error copying test cases:', error);
    throw error;
  }
};

// ----------------------------
// Test-case generation via LLM
// ----------------------------

/**
 * Generate litmus test-cases from raw policy markdown/plain-text.
 * Returns the list of TestCase objects produced by the backend.
 */
export const generateTestCases = async (
  accessToken: string,
  blockNote: BlockNote,
  agentId?: string,
): Promise<TestCase[]> => {
  const response = await fetch(SERVER_ROUTES.AGENTS.GENERATE_TEST_CASES, {
    method: 'POST',
    headers: getAuthHeaders({ accessToken: accessToken }),
    body: JSON.stringify({
      block_note: blockNote,
      ...(agentId ? { agent_id: agentId } : {}),
    }),
  });

  if (!response.ok) {
    const error = await response.json();
    throw new Error(error.error || 'Failed to generate test cases');
  }

  const data = await response.json();
  return data.test_cases as TestCase[];
};

export const getVoices = async (
  accessToken: string,
  filter: AgentVoicesFilter,
): Promise<AgentVoice[]> => {
  try {
    const response = await fetch(SERVER_ROUTES.VOICES.GET_VOICES, {
      method: 'POST',
      headers: getAuthHeaders({ accessToken: accessToken }),
      body: JSON.stringify({
        gender: filter.gender,
      }),
    });

    if (!response.ok) {
      const error = await response.json();
      throw new Error(error.error || 'Failed to get voices');
    }

    const data = await response.json();
    return data;
  } catch (error) {
    console.error('Error in getting agent voices:', error);
    throw error;
  }
};

export const getExperiments = async (
  accessToken: string,
  agent_template_id: string,
): Promise<GetExperimentsResponse> => {
  try {
    const response = await fetch(SERVER_ROUTES.AGENTS.GET_EXPERIMENTS, {
      method: 'POST',
      headers: getAuthHeaders({ accessToken: accessToken }),
      body: JSON.stringify({
        agent_template_id: agent_template_id,
      }),
    });

    if (!response.ok) {
      const error = await response.json();
      throw new Error(error.error || 'Failed to get experiments');
    }

    const data = await response.json();
    return data;
  } catch (error) {
    console.error('Error in getting experiments:', error);
    throw error;
  }
};

// Shared Code ↔ Agent linking (post-conversation)
export const attachPostConversationRef = async (
  accessToken: string,
  agent_id: string,
  version_id: string,
): Promise<Agent> => {
  const response = await fetch(SERVER_ROUTES.AGENTS.ATTACH_POST_CONVERSATION_REF, {
    method: 'POST',
    headers: getAuthHeaders({ accessToken: accessToken }),
    body: JSON.stringify({ agent_id, version_id }),
  });
  if (!response.ok) {
    const err = await response.json().catch(() => ({}));
    throw new Error(err.error || 'Failed to attach code reference');
  }
  return (await response.json()) as Agent;
};

export const detachPostConversationRef = async (
  accessToken: string,
  agent_id: string,
): Promise<Agent> => {
  const response = await fetch(SERVER_ROUTES.AGENTS.DETACH_POST_CONVERSATION_REF, {
    method: 'POST',
    headers: getAuthHeaders({ accessToken: accessToken }),
    body: JSON.stringify({ agent_id }),
  });
  if (!response.ok) {
    const err = await response.json().catch(() => ({}));
    throw new Error(err.error || 'Failed to detach code reference');
  }
  return (await response.json()) as Agent;
};

export const pullLatestPostConversation = async (
  accessToken: string,
  agent_id: string,
): Promise<Agent & { post_conversation_pull_latest?: boolean }> => {
  const response = await fetch(SERVER_ROUTES.AGENTS.PULL_LATEST_POST_CONVERSATION, {
    method: 'POST',
    headers: getAuthHeaders({ accessToken: accessToken }),
    body: JSON.stringify({ agent_id }),
  });
  if (!response.ok) {
    const err = await response.json().catch(() => ({}));
    throw new Error(err.error || 'Failed to pull latest code version');
  }
  return (await response.json()) as Agent & { post_conversation_pull_latest?: boolean };
};

// Shared Code ↔ Agent linking (executable blocks)
export const attachExecutableBlockRef = async (
  accessToken: string,
  agent_id: string,
  version_id: string,
): Promise<Agent> => {
  const response = await fetch(SERVER_ROUTES.AGENTS.ATTACH_EXECUTABLE_BLOCK_REF, {
    method: 'POST',
    headers: getAuthHeaders({ accessToken: accessToken }),
    body: JSON.stringify({ agent_id, version_id }),
  });
  if (!response.ok) {
    const msg = await response.text();
    throw new Error(msg || 'Failed to attach executable code block');
  }
  return (await response.json()) as Agent;
};

export const detachExecutableBlockRef = async (
  accessToken: string,
  agent_id: string,
  attachment_id: string,
): Promise<Agent> => {
  const response = await fetch(SERVER_ROUTES.AGENTS.DETACH_EXECUTABLE_BLOCK_REF, {
    method: 'POST',
    headers: getAuthHeaders({ accessToken: accessToken }),
    body: JSON.stringify({ agent_id, attachment_id }),
  });
  if (!response.ok) {
    const msg = await response.text();
    throw new Error(msg || 'Failed to detach executable code block');
  }
  return (await response.json()) as Agent;
};

export const pullLatestExecutableBlock = async (
  accessToken: string,
  agent_id: string,
  attachment_id: string,
): Promise<Agent & { executable_block_pull_latest?: boolean }> => {
  const response = await fetch(SERVER_ROUTES.AGENTS.PULL_LATEST_EXECUTABLE_BLOCK, {
    method: 'POST',
    headers: getAuthHeaders({ accessToken: accessToken }),
    body: JSON.stringify({ agent_id, attachment_id }),
  });
  if (!response.ok) {
    const msg = await response.text();
    throw new Error(msg || 'Failed to pull latest executable code block');
  }
  return (await response.json()) as any;
};

export const createOrUpdateExperiment = async (
  accessToken: string,
  experiment: Experiment,
  fullName: string,
): Promise<Experiment[]> => {
  try {
    const response = await fetch(SERVER_ROUTES.AGENTS.CREATE_OR_UPDATE_EXPERIMENT, {
      method: 'POST',
      headers: getAuthHeaders({ accessToken: accessToken }),
      body: JSON.stringify({
        ...experiment,
        full_name: fullName,
      }),
    });

    if (!response.ok) {
      const error = await response.json();
      throw new Error(error.error || 'Failed to create or update experiment');
    }

    const data = await response.json();
    return data;
  } catch (error) {
    console.error('Error in creating or update experiment:', error);
    throw error;
  }
};

export const deleteExperiment = async (
  accessToken: string,
  experiment_id: string,
): Promise<Experiment[]> => {
  try {
    const response = await fetch(SERVER_ROUTES.AGENTS.DELETE_EXPERIMENT, {
      method: 'POST',
      headers: getAuthHeaders({ accessToken: accessToken }),
      body: JSON.stringify({
        experiment_id: experiment_id,
      }),
    });

    if (!response.ok) {
      const error = await response.json();
      throw new Error(error.error || 'Failed to delete experiment');
    }

    const data = await response.json();
    return data;
  } catch (error) {
    console.error('Error in deleting experiment:', error);
    throw error;
  }
};

export const runCodeBlock = async (
  accessToken: string,
  activeCodeBlock: string,
  testInput: any,
  selectedAgent: Agent,
): Promise<RunCodeBlockResponse[]> => {
  try {
    const response = await fetch(SERVER_ROUTES.AGENTS.RUN_CODE_BLOCK, {
      method: 'POST',
      headers: getAuthHeaders({ accessToken: accessToken }),
      body: JSON.stringify({
        active_code_block: activeCodeBlock,
        test_input: testInput,
        selected_agent: selectedAgent,
      }),
    });

    if (!response.ok) {
      const error = await response.json();
      throw new Error(error.error || 'Failed to run code block');
    }

    const data = await response.json();
    return data;
  } catch (error) {
    console.error('Error in running code block:', error);
    throw error;
  }
};

export const uploadScenarioFiles = async (
  accessToken: string,
  files: File[],
  agentId: string,
  documentName: string,
  kind: ImportItemKind = ImportItemKind.SCENARIO,
): Promise<void> => {
  try {
    // Create form data
    const formData = new FormData();
    files.forEach((file) => formData.append('files', file));
    formData.append('name', documentName);
    formData.append('agent_id', agentId);
    formData.append('kind', kind);

    const response = await fetch(SERVER_ROUTES.AGENTS.UPLOAD_POLICY, {
      method: 'POST',
      headers: getAuthHeaders({ accessToken: accessToken, contentType: '' }),
      body: formData,
    });

    if (!response.ok) {
      const error = await response.json();
      throw new Error(error.error || 'Failed to upload scenario files');
    }

    // No further processing needed; backend queues markdown imports server-side.
    return;
  } catch (error) {
    console.error('Error uploading scenario files:', error);
    throw error;
  }
};

export const duplicateAgent = async (
  accessToken: string,
  agentId: string,
  fullName: string,
  agentType: AgentType,
  name: string,
): Promise<Agent> => {
  try {
    const response = await fetch(SERVER_ROUTES.AGENTS.DUPLICATE_AGENT, {
      method: 'POST',
      headers: getAuthHeaders({ accessToken: accessToken }),
      body: JSON.stringify({
        agent_id: agentId,
        full_name: fullName,
        agent_type: agentType,
        name: name,
      }),
    });

    if (!response.ok) {
      const error = await response.json();
      throw new Error(error.error || 'Failed to duplicate agent');
    }

    const data = await response.json();
    return data;
  } catch (error) {
    console.error('Error duplicating agent:', error);
    throw error;
  }
};

export const unlockAgent = async (
  accessToken: string,
  agent_id: string,
  fullName: string,
): Promise<Agent> => {
  const headers = getAuthHeaders({ accessToken: accessToken });

  const response = await fetch(SERVER_ROUTES.AGENTS.UNLOCK_AGENT, {
    method: 'POST',
    headers,
    body: JSON.stringify({ agent_id, full_name: fullName }),
  });

  if (!response.ok) {
    throw new Error('Failed to unlock agent');
  }

  const data = await response.json();
  return data;
};

export const generateCommitMessage = async (
  accessToken: string,
  agentName: string,
  diffs: DiffSection[],
): Promise<string> => {
  try {
    const response = await fetch(SERVER_ROUTES.AGENTS.GENERATE_COMMIT_MESSAGE, {
      method: 'POST',
      headers: getAuthHeaders({ accessToken: accessToken }),
      body: JSON.stringify({
        agent_name: agentName,
        diffs: diffs,
      }),
    });

    if (!response.ok) {
      const error = await response.json();
      throw new Error(error.error || 'Failed to generate commit message');
    }

    const data = await response.json();
    return data.commit_message;
  } catch (error) {
    console.error('Error generating commit message:', error);
    throw error;
  }
};

interface GetTestSuiteRunsArgsIface {
  accessToken: string;
  agentTemplateId: string;
  limit?: number;
  offset?: number;
}

export const getTestSuiteRuns = async (
  args: GetTestSuiteRunsArgsIface,
): Promise<{ items: TestSuiteRun[]; total: number } | TestSuiteRun[]> => {
  const { accessToken, agentTemplateId, limit, offset } = args;
  const headers = getAuthHeaders({ accessToken: accessToken });

  const params = new URLSearchParams({ agent_template_id: agentTemplateId });
  if (typeof limit === 'number') params.append('limit', String(limit));
  if (typeof offset === 'number') params.append('offset', String(offset));

  const response = await fetch(`${SERVER_ROUTES.AGENTS.GET_TEST_SUITE_RUNS}?${params.toString()}`, {
    headers,
  });

  if (!response.ok) {
    const error = await response.json();
    throw new Error(error.error || 'Failed to fetch test suite runs');
  }

  const data = await response.json();
  return data;
};

export const getTestSuiteRunDetail = async (
  accessToken: string,
  testSuiteRunId: string,
): Promise<TestSuiteRun> => {
  const headers = getAuthHeaders({ accessToken: accessToken });

  const params = new URLSearchParams({
    test_suite_run_id: testSuiteRunId,
  });

  const response = await fetch(
    `${SERVER_ROUTES.AGENTS.TEST_SUITE_RUN_DETAIL}?${params.toString()}`,
    { headers },
  );

  if (!response.ok) {
    const error = await response.json();
    throw new Error(error.error || 'Failed to fetch test suite run detail');
  }

  const data = await response.json();
  return data;
};

export const runRegression = async (
  accessToken: string,
  request: RunRegressionRequest,
): Promise<{ job_id?: string; test_suite_run_id?: string; error?: string }> => {
  const response = await fetch(SERVER_ROUTES.AGENTS.RUN_REGRESSION, {
    method: 'POST',
    headers: getAuthHeaders({ accessToken: accessToken }),
    body: JSON.stringify(request),
  });

  const data = await response.json();
  if (!response.ok) {
    throw new Error(data?.error || 'Failed to start regression run');
  }
  return data;
};

export const createTestCase = async (
  accessToken: string,
  agentId: string,
  testCase: Partial<CreateTestCase>,
): Promise<{ success: boolean; test_case_id?: string; message?: string; error?: string }> => {
  try {
    // Ensure metadata is an object (DB disallows null)
    const sanitisedTestCase: Partial<CreateTestCase> = {
      ...testCase,
      metadata: testCase.metadata ?? {},
    };

    const response = await fetch(SERVER_ROUTES.AGENTS.CREATE_TEST_CASE, {
      method: 'POST',
      headers: getAuthHeaders({ accessToken: accessToken }),
      body: JSON.stringify({
        agent_id: agentId,
        test_case: sanitisedTestCase,
      }),
    });

    const data = await response.json();

    if (response.ok) {
      return {
        success: true,
        test_case_id: data.test_case_id,
        message: data.message,
      };
    }

    const errorMsg =
      typeof data?.error === 'string'
        ? data.error
        : data?.error
          ? JSON.stringify(data.error)
          : 'Failed to create test case';

    return {
      success: false,
      error: errorMsg,
    };
  } catch (error) {
    console.error('Error creating test case:', error);
    return {
      success: false,
      error: 'An error occurred while creating the test case',
    };
  }
};

interface FetchChangeLogsArgsIface {
  accessToken: string;
  templateId: string;
  page?: number;
  itemsPerPage?: number;
}

export const fetchChangeLogs = async (
  args: FetchChangeLogsArgsIface,
): Promise<PaginatedChangeLogs> => {
  const { accessToken, templateId, page, itemsPerPage } = { page: 1, itemsPerPage: 20, ...args };
  const headers = getAuthHeaders({ accessToken: accessToken });

  const response = await fetch(SERVER_ROUTES.AGENTS.GET_CHANGE_LOGS, {
    method: 'POST',
    headers,
    body: JSON.stringify({
      agent_template_id: templateId,
      page,
      items_per_page: itemsPerPage,
    }),
  });

  if (!response.ok) {
    throw new Error('Failed to fetch change logs');
  }

  return (await response.json()) as PaginatedChangeLogs;
};

export const addChangeLog = async (
  accessToken: string,
  templateId: string,
  title: string,
  fullName: string,
): Promise<ChangeLog> => {
  const headers = getAuthHeaders({ accessToken: accessToken });

  const response = await fetch(SERVER_ROUTES.AGENTS.ADD_CHANGE_LOG, {
    method: 'POST',
    headers,
    body: JSON.stringify({
      agent_template_id: templateId,
      title,
      full_name: fullName,
    }),
  });

  if (!response.ok) {
    const err = await response.json();
    throw new Error(err.error || 'Failed to add change log');
  }

  return (await response.json()) as ChangeLog;
};

export const stopTests = async (
  accessToken: string,
  testSuiteRunId: string,
): Promise<{ success: boolean; error?: string }> => {
  try {
    const response = await fetch(SERVER_ROUTES.AGENTS.STOP_TESTS, {
      method: 'POST',
      headers: getAuthHeaders({ accessToken: accessToken }),
      body: JSON.stringify({
        test_suite_run_id: testSuiteRunId,
      }),
    });

    const data = await response.json();

    if (!response.ok) {
      return {
        success: false,
        error: data.error || 'Failed to stop tests',
      };
    }

    return {
      success: true,
    };
  } catch (error) {
    console.error('Error stopping tests:', error);
    return {
      success: false,
      error: 'An error occurred while stopping the tests',
    };
  }
};
