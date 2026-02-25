import { BRAND_POLICY } from '@/app/(dashboard)/agents/detail/markdown/brandPolicy';
import { RULE_POLICY } from '@/app/(dashboard)/agents/detail/markdown/rulePolicy';
import { SCENARIO_POLICY } from '@/app/(dashboard)/agents/detail/markdown/scenarioPolicy';
import { OVERRIDES_POLICY } from '@/app/(dashboard)/agents/detail/markdown/overridePolicy';
import { AgentType } from '@/app/(dashboard)/agents/types';
import { SUPPORTING_DOCS_POLICY } from '@/app/(dashboard)/agents/detail/markdown/supportingDocsPolicy';

// Create file entries for each policy
const policyFiles = [BRAND_POLICY, RULE_POLICY, OVERRIDES_POLICY].map((policy) => ({
  name: policy.name,
  type: 'markdown',
  isDevModeOnly: policy.name === 'overrides',
}));

const scenarioFiles = [SCENARIO_POLICY].map((scenario) => ({
  name: scenario.name,
  type: 'markdown',
}));

const supportingDocsFiles = [SUPPORTING_DOCS_POLICY].map((document) => ({
  name: document.name,
  type: 'markdown',
}));

export const agentDefaultFileList = [
  {
    name: 'policies',
    files: [
      // TODO: Get policy files from API
      ...policyFiles,
    ],
    folders: [
      {
        name: 'scenarios',
        files: [...scenarioFiles],
        canAddFiles: true,
      },
      {
        name: 'supporting_docs',
        files: [...supportingDocsFiles],
        canAddFiles: true,
      },
    ],
    isDevModeOnly: false,
  },
  {
    name: 'data_sources',
    files: [
      {
        name: 'knowledge_base',
        type: 'component',
        isDevModeOnly: false,
        medium: [AgentType.CHAT, AgentType.VOICE, AgentType.REASONING],
      },
      {
        name: 'apis_overview',
        type: 'component',
        isDevModeOnly: false,
        medium: [AgentType.CHAT, AgentType.VOICE],
      },
    ],
    isDevModeOnly: false,
  },
  {
    name: 'personalization',
    files: [
      {
        name: 'identities',
        type: 'component',
        isDevModeOnly: false,
        medium: [AgentType.CHAT, AgentType.VOICE, AgentType.REASONING],
      },
      {
        name: 'phone',
        type: 'component',
        isDevModeOnly: false,
        medium: [AgentType.VOICE],
      },
      {
        name: 'conversation',
        type: 'component',
        isDevModeOnly: false,
        medium: [AgentType.CHAT, AgentType.VOICE, AgentType.REASONING],
      },
      {
        name: 'session_analysis_config',
        type: 'component',
        isDevModeOnly: false,
        medium: [AgentType.CHAT, AgentType.VOICE, AgentType.REASONING],
      },
    ],
    isDevModeOnly: false,
  },
  {
    name: 'evaluation',
    files: [
      {
        name: 'agent_changes',
        type: 'component',
        isDevModeOnly: false,
        medium: [AgentType.CHAT, AgentType.VOICE, AgentType.REASONING],
      },
      {
        name: 'experiments',
        type: 'component',
        isDevModeOnly: false,
        medium: [AgentType.CHAT, AgentType.VOICE, AgentType.REASONING],
      },
      {
        name: 'test_cases',
        type: 'component',
        isDevModeOnly: false,
        medium: [AgentType.CHAT, AgentType.VOICE, AgentType.REASONING],
      },
      {
        name: 'test_suite_runs',
        type: 'component',
        isDevModeOnly: false,
        medium: [AgentType.CHAT, AgentType.VOICE, AgentType.REASONING],
      },
      {
        name: 'changelog',
        type: 'component',
        isDevModeOnly: false,
        medium: [AgentType.CHAT, AgentType.VOICE, AgentType.REASONING],
      },
    ],
    isDevModeOnly: false,
  },
  {
    name: 'advanced',
    files: [
      {
        name: 'global_variables',
        type: 'component',
        isDevModeOnly: false,
        medium: [AgentType.CHAT, AgentType.VOICE, AgentType.REASONING],
      },
      {
        name: 'initialization_code',
        type: 'component',
        isDevModeOnly: false,
        medium: [AgentType.CHAT, AgentType.VOICE, AgentType.REASONING],
      },
      {
        name: 'post_conversation_code',
        type: 'component',
        isDevModeOnly: false,
        medium: [AgentType.CHAT, AgentType.VOICE, AgentType.REASONING],
      },
      {
        name: 'code_blocks',
        type: 'component',
        isDevModeOnly: false,
        medium: [AgentType.CHAT, AgentType.VOICE, AgentType.REASONING],
      },
    ],
    isDevModeOnly: false,
  },
  {
    name: 'dev_mode',
    files: [
      {
        name: 'system_prompt',
        type: 'component',
        isDevModeOnly: true,
        medium: [AgentType.CHAT, AgentType.VOICE, AgentType.REASONING],
      },
      {
        name: 'guardrails',
        type: 'component',
        isDevModeOnly: true,
        medium: [AgentType.CHAT, AgentType.VOICE, AgentType.REASONING],
      },
      {
        name: 'processing_code',
        type: 'component',
        isDevModeOnly: true,
        medium: [AgentType.CHAT, AgentType.VOICE, AgentType.REASONING],
      },
      {
        name: 'mcp',
        type: 'component',
        isDevModeOnly: true,
        medium: [AgentType.CHAT, AgentType.VOICE],
      },
      {
        name: 'recording_config',
        type: 'component',
        isDevModeOnly: true,
        medium: [AgentType.CHAT, AgentType.VOICE, AgentType.REASONING],
      },
      {
        name: 'repeat_session_config',
        type: 'component',
        isDevModeOnly: true,
        medium: [AgentType.CHAT, AgentType.VOICE, AgentType.REASONING],
      },
      // session_analysis_config moved to personalization
    ],
    isDevModeOnly: true,
  },
];
