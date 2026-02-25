import { List } from 'lucide-react';
import type { SharedCodeVersion } from '../code_blocks/types';
import { LLMAction } from '../actions/types';
import { PaginationInfo } from '../dashboard/types';
import { Pagination } from '../knowledge/types';
import { AtlasReferenceType, AtlasReferenceSection } from '@/app/constants/atlasTools';
import type { AppPartialBlock } from '@/lib/blocknote/schema';

// JSON value type for schema-less fields validated by the backend as JSON objects
export type JsonValue = string | number | boolean | null | JsonValue[] | JsonObject;
export type JsonObject = { [key: string]: JsonValue };

export enum ConversationState {
  CHAT_STARTED,
  CHAT_ENDED,
}
export type WebSocketStatus = 'connected' | 'disconnected' | 'connecting';

export enum AgentDetailFolders {
  POLICY_SCENARIOS = 'policies/scenarios',
  POLICY_SUPPORTING_DOCS = 'policies/supporting_docs',
  POLICIES = 'policies',
  DATA_SOURCES = 'data_sources',
  PERSONALIZATION = 'personalization',
  EVALUATION = 'evaluation',
  ADVANCED = 'advanced',
  DEV_MODE = 'dev_mode',
}

export enum AgentDetailFiles {
  BRAND = 'brand',
  RULES = 'rules',
  OVERRIDES = 'overrides',
  SUPPORTING_DOCS = 'supporting_docs',
  SCENARIOS = 'scenarios',
  KNOWLEDGE_BASE = 'knowledge_base',
  APIS_OVERVIEW = 'apis_overview',
  IDENTITIES = 'identities',
  PHONE = 'phone',
  CONVERSATION = 'conversation',
  AGENT_CHANGES = 'agent_changes',
  EXPERIMENTS = 'experiments',
  TEST_RESULTS = 'test_results',
  TEST_SUITE_RUNS = 'test_suite_runs',
  TEST_CASES = 'test_cases',
  SYSTEM_PROMPT = 'system_prompt',
  GUARDRAILS = 'guardrails',
  PROCESSING_CODE = 'processing_code',
  RECORDING_CONFIG = 'recording_config',
  REPEAT_SESSION_CONFIG = 'repeat_session_config',
  MCP = 'mcp',
  SESSION_ANALYSIS_CONFIG = 'session_analysis_config',
  GLOBAL_VARIABLES = 'global_variables',
  INITIALIZATION_CODE = 'initialization_code',
  POST_CONVERSATION_CODE = 'post_conversation_code',
  CODE_BLOCKS = 'code_blocks',
  CHANGELOG = 'changelog',
}

// Source of post-conversation code content
export enum PostConversationSource {
  INLINE = 'inline',
  REF = 'ref',
}
// Shape of the read-only ref metadata, reusing shared code version fields
export type PostConversationCodeRef = Pick<
  SharedCodeVersion,
  'id' | 'version' | 'status' | 'template_id' | 'created_at' | 'created_by_id' | 'created_by_name'
> & {
  template_name: string;
};

export interface LogLine {
  level: 'DEBUG' | 'INFO' | 'WARNING' | 'ERROR' | 'CRITICAL';
  msg: string;
}

export interface ToolLogs {
  name: string;
  duration_ms: number;
  logs: (string | LogLine)[];
  timestamp: number;
  output: string;
  args: string;
  success: boolean;
}

// Shared executable code refs returned with agent payload for UI metadata
export interface ExecutableCodeBlockRefMeta {
  id: string; // attachment id
  template_id: string;
  template_name: string;
  version_id: string;
  version: number;
  status: string;
  created_by_id?: string;
  created_by_name?: string;
  created_at?: string;
}

export enum AgentDetailFileSection {
  // Conversation
  WELCOME_MESSAGES = 'welcome_messages',
  INACTIVITY_CONFIG = 'inactivity_config',
  CLOSE_TICKET_CONFIG = 'close_ticket_config',
  HUMAN_TRANSFER_CONFIG = 'human_transfer_config',
  SPEECH = 'speech',
  BACKGROUND_NOISE = 'background_noise',
  TRANSCRIPTION = 'transcription',
  VOICEMAIL_CONFIG = 'voicemail_config',
  SMS_CONFIG = 'sms_config',
  DWR_CONFIG = 'dwr_config',
}

export enum AgentKey {
  POLICIES_BRAND = 'policies.brand',
  POLICIES_RULES = 'policies.rules',
  POLICIES_OVERRIDES = 'policies.overrides',
  POLICIES_SCENARIOS = 'policies.scenarios',
  POLICIES_SUPPORTING_DOCS = 'policies.supporting_docs',
  IDENTITY_CONFIG = 'identity_config',
  WELCOME_MESSAGE_CONFIG = 'welcome_message_config',
  BOOSTED_WORDS = 'boosted_words',
  INACTIVITY_CONFIG = 'inactivity_config',
  INITIAL_SPEAKER = 'initial_speaker',
  RAG_CONFIG = 'rag_config',
  ACTIONS = 'actions',
  CODE_BLOCKS = 'executable_code_blocks',
  INITIALIZATION_CODE = 'initialization_code',
  POST_CONVERSATION_CODE = 'post_conversation_code',
  SYSTEM_PROMPT = 'system_prompt',
  HUMAN_TRANSFER_CONFIG = 'human_transfer_config',
  CLOSE_TICKET_CONFIG = 'close_ticket_config',
  VOICE_CONFIG = 'voice_config',
  RECORDING_CONFIG = 'recording_config',
  DELAY_CONFIG = 'delay_config',
  VARIABLE_STORE_SCHEMA = 'variable_store_schema',
  MCP_CONFIG = 'mcp_config',
  // Labels for nested objects
  WELCOME_MESSAGES = 'welcome_messages', // Agent identity properties
  IDENTITIES = 'identities', // Agent identity properties
  VOICE_SETTINGS = 'voice_settings', // Voice configuration properties
  TRANSFER_REASONS = 'transfer_reasons', // Transfer reason properties
  KB_CONFIGS = 'kb_configs', // Knowledge base configuration properties
  STEPS = 'steps', // Inactivity step properties
  VOICEMAIL_CONFIG = 'voicemail_config',
  SMS_CONFIG = 'sms_config',
  DWR_CONFIG = 'dwr_config',
  SESSION_ANALYSIS_CONFIG = 'session_analysis_config',
}

// OpenAI Related Types
export enum MessageRole {
  TOOL = 'tool',
  ASSISTANT = 'assistant',
  USER = 'user',
  SYSTEM = 'system',
}

// NonOpenAI Related Types
export type ExternalMessageRole = 'bot' | 'unknown';

export type MessageType = 'chat' | 'info' | 'internet' | 'guardrail' | 'end_chat' | 'transfer';

interface OpenAIUrl {
  url: string;
}

// Document source for RAG
export interface DocumentPreview {
  source: string;
  title: string;
}

// Function call types
export interface Function {
  arguments: string;
  description?: string;
  name: string;
}

export enum ToolCallStatus {
  PROCESSING = 'processing',
  COMPLETE = 'complete',
}

export enum ChatWithStats_ToolCallFunctionName {
  QUERY_TICKET_DATA = 'query_ticket_data',
  RUN_PYTHON_CODE = 'run_python_code',
}

export enum ChatWithStats_GeneratedCodeType {
  ELASTICSEARCH = 'elasticsearch',
  PYTHON = 'python',
}

export enum ChatWithStats_CodeLanguage {
  JSON = 'json',
  PYTHON = 'python',
}

// Enums for tool call code types and titles
export enum ChatWithStatsToolCallCodeType {
  JSON = 'json',
  PYTHON = 'python',
}

export enum ChatWithStatsToolCallTitle {
  JSON = 'Elasticsearch Query',
  PYTHON = 'Python Code',
}

export interface ToolCall {
  id: string;
  type: 'function';
  function: Function;
}

export interface ImageInput {
  type: 'image_url';
  image_url: OpenAIUrl;
}

export interface TextInput {
  type: 'text';
  text: string;
}

export type ContentItem = TextInput | ImageInput;

// OpenAIMessage interface
export interface OpenAIMessage {
  // id of the message
  id?: string;
  // Role of the message sender
  role: MessageRole | ExternalMessageRole | MessageType;

  // Content can be string, array of ImageInput, or null
  content: null | string | ContentItem[];

  // Tool call id if the message is a tool call response
  tool_call_id?: string | null;

  // Tool calls if the message is a tool call response
  tool_calls?: ToolCall[] | null;

  timestamp?: number | null;

  // Is this the final message?
  final?: boolean;

  // RAG sources used when generating this message
  sources?: DocumentPreview[];

  // Logs for the message
  logs?: ToolLogs | null;
  variable_store?: Record<string, unknown> | null;

  // User references for contextual information - flexible structure for future expansion
  user_references?: {
    // Simple ticket ID references
    ticket_ids?: string[];
    // Detailed references with full context (tickets, graphs, etc.)
    references?: Array<{
      type: AtlasReferenceType;
      id: string;
      label?: string;
      // Optional metadata for expanded context
      metadata?: {
        clicked_section?: AtlasReferenceSection | string; // e.g., "agent", "status", "tags"
        section_value?: string; // e.g., agent ID, status value
        full_data?: string; // Complete ticket/graph data if needed
        [key: string]: string | undefined; // Allow arbitrary metadata for future expansion
      };
    }>;
  };

  // UI metadata for special rendering
  ui_meta?: {
    synthetic?: boolean;
    log_type?: string;
  };

  // IDs of scenarios injected on this turn (DPI feature)
  injected_scenario_ids?: string[] | null;
}

export interface UserMessage extends OpenAIMessage {
  role: MessageRole.USER;
}

export interface SystemMessage extends OpenAIMessage {
  role: MessageRole.SYSTEM;
}

export interface AssistantOrToolMessage extends OpenAIMessage {
  role: MessageRole.ASSISTANT | MessageRole.TOOL;
}

// Note: executable_code_block_refs is defined directly on Agent (see Agent type below).

// ====== Litmus Tests Related Types ======

// Per-agent assignment for a test case with overrides
export interface TestCaseAssignment {
  // Assignment ID
  id: string;

  // Agent template this assignment is for
  agent_template_id: string;

  // Optional overrides which seed the agent's variable store before the first turn.
  // Schema-less: can contain any JSON values depending on the agent's use case.
  variable_store_overrides?: Record<string, unknown>;

  // Optional values passed to initialization code when run_initialization_code is enabled.
  // Schema-less: structure depends on the agent's initialization code implementation.
  initialization_values?: Record<string, unknown>;

  // List of tools allowed to execute for this test case
  real_tool_allow_list?: string[];

  // Whether to run initialization code before first turn
  run_initialization_code?: boolean;
}

// Type for creating new assignments (id is generated by backend)
export type CreateTestCaseAssignment = Omit<TestCaseAssignment, 'id'>;

export interface TestCase {
  // Unique ID for the test case (version)
  id: string;

  // Template ID - stable identity for the test case across versions
  template_id?: string;

  // Name of the test case (from template)
  name: string;

  // Description of the test case
  description: string;

  // Sample conversation
  sample_conversation: OpenAIMessage[];

  // Additional metadata for the test case (source info, regression flags, etc.)
  // Backend always returns at least {} (default=dict)
  metadata: Record<string, unknown>;

  // When the test should be considered a failure
  when_to_fail: string[];

  // Max steps for the conversation
  max_steps: number;

  // Guidelines for the user scenario
  user_scenario_guide: string;

  // Number of simulations to run per test case (1-20, default: 3)
  simulations_per_run: number;

  // Snapshot of relevant policy markdown used when the test was created
  // Only populated during LLM generation, not stored in DB
  policy_snapshot?: string;

  // Per-agent assignments with overrides (replaces flat override fields)
  // Always an array from the backend - empty if no assignments
  assignments: TestCaseAssignment[];

  // Timestamp when the test case was created (ISO string)
  // Backend always sets this via auto_now_add
  created_at: string;

  // Organizational tags
  // Backend always returns at least [] (default=list)
  tags: string[];

  // === Versioning fields ===
  // Version number (null for drafts, 1+ for committed versions)
  version?: number | null;

  // Whether this is a draft (version=null)
  is_draft?: boolean;

  // Whether this is a committed version (version!=null)
  is_committed?: boolean;

  // Timestamp when this version was published (only for committed versions)
  published_at?: string | null;
}

// Type for creating test cases
// - id: generated by backend
// - assignments: uses create type (no id field)
// - metadata, tags, created_at: have backend defaults, optional on create
export type CreateTestCase = Omit<
  TestCase,
  'id' | 'assignments' | 'metadata' | 'tags' | 'created_at'
> & {
  assignments?: CreateTestCaseAssignment[];
  metadata?: Record<string, unknown>;
  tags?: string[];
};

// Type for updating test cases (assignments use create type since id is server-generated)
export type UpdateTestCase = Partial<Omit<TestCase, 'id' | 'assignments'>> & {
  assignments?: CreateTestCaseAssignment[];
};

// Add enum for test result status
export enum TestResultStatus {
  PASSED = 'passed',
  FAILED = 'failed',
  DEVIATED = 'deviated',
  CANCELLED = 'cancelled',
}

// Represents a single simulation result within a test result
export interface SimulationResult {
  // The conversation generated during this simulation
  generated_conversation: OpenAIMessage[];

  // The status of this simulation
  status: TestResultStatus;

  // The reasoning for this simulation's status
  status_reasoning: string;

  // Optional agent session id (e.g., "litmus_...") for this simulation
  session_id?: string;
}

// Represents a single execution of a test case (with multiple simulations)
export interface TestResult {
  id: string;

  // The test case that was executed
  test_case: TestCase;

  // The agent template the test case was executed against (id reference suffices for UI needs)
  agent_template: string;

  // agent version of the agent which was used to run the test case
  agent_version: string;

  // agent id of the agent which was used to run the test case
  agent_id: string;

  // Array of simulation results (replaces individual status, status_reasoning, generated_conversation)
  simulation_results: SimulationResult[];

  // Timestamp when the test run was created
  created_at: string;
}

export enum TestSuiteRunStatus {
  NOT_STARTED = 'not_started',
  RUNNING = 'running',
  COMPLETED = 'completed',
  FAILED = 'failed',
  CANCELLED = 'cancelled',
}

export interface TestSuiteRun {
  id: string;
  agent: string;
  // Agent version against which the suite was run. "0.0" indicates draft.
  agent_version: string;
  status: TestSuiteRunStatus;
  job_id?: string;
  initiated_by_id: string;
  initiated_by_name: string;
  // For summary serializer we only receive the count. For detail we receive full array.
  test_cases: number | TestCase[];
  // Populated only in detail response
  test_results?: TestResult[];
  total_simulations: number;
  pass_rate: number;
  created_at: string;
  updated_at: string;
}

export interface RunRegressionRequest {
  agent_id: string;
  N: number;
  filters?: Record<string, any>;
}
// ====== End: Litmus Tests Related Types ======

export type KBConfig = {
  kb_id: string;
  num_docs: number;
  priority: number;
};

export type RAGConfig = {
  final_doc_count: number;
  contextual_query: boolean;
  kb_configs: KBConfig[];
};

export type RepeatSessionConfig = {
  enabled: boolean;
  lookback_minutes: number;
  fields_to_match: string[];
};

export enum GuardrailHandleMethod {
  RETRY = 'retry',
  TRANSFER = 'transfer',
}

export interface Guardrail {
  id: string;
  name: string;
  trigger: string;
  handle_method: GuardrailHandleMethod;
  enabled: boolean;
}

/**
 * Supported languages for voice agents.
 *
 * SYNC REQUIRED: Keep in sync with Python definitions in:
 * - shared/enums/language.py (canonical source)
 *
 * Also update workflows/frontend/lists/agents/languageOptionsList.tsx
 * when adding new languages.
 */
export enum Language {
  // English variants
  EN_US = 'en-US', // English (US)
  EN_GB = 'en-GB', // English (UK)
  EN_IN = 'en-IN', // English (India)

  // Multilingual
  MULTI = 'multi', // deepgram multilingual

  EN_ES = 'en-ES', // English and spanish

  // Spanish variants
  ES_419 = 'es-419', // Spanish (Latin America)
  ES = 'es', // Spanish (Spain)

  // Other languages
  FR = 'fr', // French
  ZH = 'zh', // Chinese
  DE = 'de', // German
  HI = 'hi', // Hindi
  AR = 'ar', // Arabic
  JA = 'ja', // Japanese
  PT_PT = 'pt-PT', // Portuguese (Portugal)
  PT_BR = 'pt-BR', // Portuguese (Brazil)
  RU = 'ru', // Russian
  IT = 'it', // Italian
  KO = 'ko', // Korean
  NL = 'nl', // Dutch
  PL = 'pl', // Polish
  ID = 'id', // Indonesian
  HE = 'he', // Hebrew
}

export enum AgentType {
  CHAT = 'CHAT',
  VOICE = 'VOICE',
  REASONING = 'REASONING',
  MULTI_MODAL = 'MULTI_MODAL',
}

// Channel enum for UI toggle and API shaping
export enum Channel {
  VOICE = 'voice',
  CHAT = 'chat',
}

export enum BeginConversationType {
  HUMAN_FIRST = 'HUMAN_FIRST',
  AI_FIRST = 'AI_FIRST',
}

export enum LLMOptions {
  CLAUDE_3_5_SONNET = 'claude-3-5-sonnet',
  CLAUDE_3_HAIKU = 'claude-3-haiku',
  GPT_4O = 'gpt-4o',
  GPT_4O_MINI = 'gpt-4o-mini',
  GPT_5 = 'gpt-5',
  GPT_5_MINI = 'gpt-5-mini',
  GPT_5_NANO = 'gpt-5-nano',
  GPT_5_1 = 'gpt-5.1',
  GPT_5_1_PRIORITY = 'gpt-5.1-priority',
  GPT_5_2 = 'gpt-5.2',
  GPT_5_2_PRIORITY = 'gpt-5.2-priority',
  OPENAI_REALTIME = 'openai-realtime',
  CLAUDE_3_7_SONNET = 'claude-3-7-sonnet',
  GEMINI_2_FLASH = 'gemini-2.0-flash',
  GEMINI_2_5_PRO = 'gemini-2.5-pro',
  GEMINI_2_5_FLASH = 'gemini-2.5-flash',
  GPT_4_1 = 'gpt-4.1',
  GPT_4_1_MINI = 'gpt-4.1-mini',
  GPT_4_1_NANO = 'gpt-4.1-nano',
  GPT_4_1_PRIORITY = 'gpt-4.1-priority',
  GPT_4_1_MINI_PRIORITY = 'gpt-4.1-mini-priority',
  CLAUDE_4_OPUS = 'claude-4-opus',
  CLAUDE_4_SONNET = 'claude-4-sonnet',
  CLAUDE_4_5_SONNET = 'claude-4-5-sonnet',
  CLAUDE_4_5_OPUS = 'claude-4-5-opus',
  CLAUDE_4_5_HAIKU = 'claude-4-5-haiku',
}

/**
 * Reasoning effort levels for model configuration.
 * Matches backend ReasoningEffort enum.
 */
export enum ReasoningEffort {
  NONE = 'none',
  MINIMAL = 'minimal',
  MEDIUM = 'medium',
  HIGH = 'high',
}

/**
 * Verbosity levels for model configuration.
 * Matches backend Verbosity enum.
 * Controls output length/detail for supported models.
 */
export enum Verbosity {
  LOW = 'low',
  MEDIUM = 'medium',
  HIGH = 'high',
}

/**
 * Model configuration structure matching backend ModelConfig.
 */
export type ModelConfig = {
  model: LLMOptions;
  reasoning_effort?: ReasoningEffort | null;
  verbosity?: Verbosity | null;
};

/**
 * Reasoning effort options for select dropdowns.
 */
export const REASONING_EFFORT_OPTIONS = [
  { value: ReasoningEffort.NONE, label: 'None' },
  { value: ReasoningEffort.MINIMAL, label: 'Minimal' },
  { value: ReasoningEffort.MEDIUM, label: 'Medium' },
  { value: ReasoningEffort.HIGH, label: 'High' },
] as const;

/**
 * Verbosity options for select dropdowns.
 */
export const VERBOSITY_OPTIONS = [
  { value: Verbosity.LOW, label: 'Low (Concise)' },
  { value: Verbosity.MEDIUM, label: 'Medium' },
  { value: Verbosity.HIGH, label: 'High (Detailed)' },
] as const;

/**
 * Hardcoded list of models that support reasoning effort.
 * TODO: Replace with shared type system once available.
 * Based on backend Models.supports_reasoning property.
 */
export const REASONING_MODELS: LLMOptions[] = [
  LLMOptions.GPT_5,
  LLMOptions.GPT_5_MINI,
  LLMOptions.GPT_5_NANO,
  LLMOptions.GPT_5_1,
  LLMOptions.GPT_5_1_PRIORITY,
  LLMOptions.GPT_5_2,
  LLMOptions.GPT_5_2_PRIORITY,
  LLMOptions.GEMINI_2_5_PRO,
  LLMOptions.GEMINI_2_5_FLASH,
  LLMOptions.CLAUDE_3_7_SONNET,
  LLMOptions.CLAUDE_4_SONNET,
  LLMOptions.CLAUDE_4_OPUS,
  LLMOptions.CLAUDE_4_5_SONNET,
  LLMOptions.CLAUDE_4_5_OPUS,
];

/**
 * Hardcoded list of models that support verbosity.
 * Based on backend Models.supports_verbosity property.
 * Currently only GPT-5 family models support verbosity.
 */
export const VERBOSITY_MODELS: LLMOptions[] = [
  LLMOptions.GPT_5,
  LLMOptions.GPT_5_MINI,
  LLMOptions.GPT_5_NANO,
  LLMOptions.GPT_5_1,
  LLMOptions.GPT_5_1_PRIORITY,
  LLMOptions.GPT_5_2,
  LLMOptions.GPT_5_2_PRIORITY,
];

/**
 * Check if a model supports reasoning effort.
 */
export const isReasoningModel = (model: LLMOptions | string | undefined): boolean => {
  if (!model) return false;
  return REASONING_MODELS.includes(model as LLMOptions);
};

/**
 * Check if a model supports verbosity.
 */
export const isVerbosityModel = (model: LLMOptions | string | undefined): boolean => {
  if (!model) return false;
  return VERBOSITY_MODELS.includes(model as LLMOptions);
};

/**
 * Get the default verbosity based on agent type.
 * Voice and Multi-modal agents default to LOW, Chat/Reasoning agents default to MEDIUM.
 */
export const getDefaultVerbosity = (agentType: AgentType | undefined): Verbosity => {
  return agentType === AgentType.VOICE || agentType === AgentType.MULTI_MODAL
    ? Verbosity.LOW
    : Verbosity.MEDIUM;
};

export type InactivityStep = {
  timeout: number; // per-step timeout in seconds (used when use_dynamic_timeout=false), defaults to 30
  sample_messages: string[];
};

export type InitialInactivityConfig = {
  enabled: boolean;
  steps: InactivityStep[];
  timeout?: number; // single value; agents will treat as fixed delay
  close_at_end?: boolean;
};

export type InactivityConfig = {
  enabled: boolean;
  use_dynamic_timeout?: boolean; // true = AI determines timeout, false = use per-step timeout
  steps: InactivityStep[];
  close_at_end: boolean;
  min_timeout?: number; // used when use_dynamic_timeout=true
  max_timeout?: number; // used when use_dynamic_timeout=true
  initial?: InitialInactivityConfig;
};

export type DTMFConfg = {
  enabled: boolean;
  delay_after_press_ms: number;
};

/**
 * Speech-to-Text (STT) transcription service providers.
 *
 * SYNC REQUIRED: Keep in sync with Python definitions in:
 * - shared/enums/language.py (canonical source)
 */
export enum TranscriptionService {
  DEEPGRAM = 'deepgram',
  GPT_4O_TRANSCRIBER = 'gpt-4o-transcriber',
  GPT_4O_MINI_TRANSCRIBER = 'gpt-4o-mini-transcriber',
  GLADIA = 'gladia',
  CARTESIA = 'cartesia',
  ELEVEN_SCRIBE = 'elevenlabs-scribe',
}

export type TranscriptionConfig = {
  service: TranscriptionService;
  smart_format: boolean;
  prompt?: string;
  zero_data_retention: boolean;
};

export type DWRSmsConfig = {
  enabled: boolean;
  phone_number?: string; // E.164 format
  reply_window_hours?: number; // 1-168 hours
  template?: string;
  traffic_percentage?: number; // 0-100
};

export type CSATConfig = {
  enabled: boolean;
  scale_min: number;
  scale_max: number;
  question: string;
  feedback_enabled: boolean;
  feedback_threshold: number;
  feedback_question: string;
};

export type DWRConfig = {
  enabled: boolean;
  traffic_percentage: number;
  sms?: DWRSmsConfig;
  csat?: CSATConfig;
};

export type CallDurationConfig = {
  enabled: boolean;
  max_duration_minutes: number;
  transfer_on_max_duration?: boolean;
  transfer_phone_number?: string;
};

export type VoiceConfig = {
  language: Language;

  //transfer config
  should_transfer_using_sip_refer?: boolean;

  //vad config
  min_silence_duration: number;
  min_speech_duration_seconds: number;
  sensitivity_threshold: number;

  //system tools provided by Giga
  allow_keypad_input_tool: boolean;
  allow_send_sms_tool: boolean;
  dtmf_config: DTMFConfg;
  background_sound_config: BackgroundSoundConfig;

  //transcription config
  transcription_config: TranscriptionConfig;

  // Voicemail
  voicemail_config?: VoicemailConfig;

  // SMS
  sms_config?: SMSConfig;

  // DWR
  dwr_config?: DWRConfig;

  // Dynamic features (dev mode only)
  dynamic_speed?: boolean;
  dynamic_language?: boolean;

  // Max call duration (dev mode only)
  call_duration_config?: CallDurationConfig;
};

// ===== MCP Types =====
export type MCPServerConfig = {
  id: string;
  script_path: string;
  args: string[];
  env: Record<string, string>;
  include_tools: string[];
  exclude_tools: string[];
};

export type MCPConfig = {
  enabled: boolean;
  namespace_prefix: string; // e.g., "mcp"
  servers: MCPServerConfig[];
};

/**
 * Text-to-Speech (TTS) voice provider options.
 *
 * SYNC REQUIRED: Keep in sync with Python definitions in:
 * - shared/enums/language.py (canonical source)
 */
export enum VoiceProvider {
  CARTESIA = 'cartesia',
  ELEVENLABS = 'elevenlabs',
  OPENAI = 'openai',
  ORPHEUS = 'orpheus',
  GEMINI = 'gemini',
  ACTUALIZE = 'actualize',
}

export enum VoiceName {
  MARISSA = 'Marissa', // Elevenlabs (our default voice)
}

export enum VoiceId {
  MARISSA = 'xlZUmEAVvodwMwBwnSV6', // Elevenlabs (our default voice)
}

export enum VoiceSpeed {
  MARISSA = 0.7,
}

export enum RoutingStrategy {
  RANDOM = 'random',
  CUSTOM = 'custom',
}

export enum Gender {
  MALE = 'male',
  FEMALE = 'female',
}

export type VoiceSettings = {
  voice_provider: VoiceProvider;
  voice_id: string;
  voice_speed: number;
  voice_name: string;
};

export type Identity = {
  agent_name: string;
  voice_settings?: VoiceSettings;
  voice_model?: string | null;
  gender: Gender;
  timezone: string;
};

export type IdentityConfig = {
  strategy: RoutingStrategy;
  identities: Identity[];
  probabilities?: Record<number, number>;
  custom_code?: string;
};

export type WelcomeMessage = {
  text: string;
  delay: number;
};

export type WelcomeMessageConfig = {
  welcome_messages: WelcomeMessage[];
  use_variation: boolean;
  instructions: string;
};

export type TransferReason = {
  name: string;
  description: string;
  phone_number: string;
  ivr_input?: string;
};

export enum BackgroundSound {
  NONE = 'none',
  CALL_CENTER = 'call_center',
  COFFEE_SHOP = 'coffee_shop',
}

export type BackgroundSoundConfig = {
  sound: BackgroundSound;
  volume: number;
};

export type CloseReason = {
  name: string;
  description: string;
};

export type CloseTicketConfig = {
  enabled: boolean;
  instructions: string;
  close_reasons: CloseReason[];
};

export type CustomTransferCode = {
  enabled: boolean;
  code: string;
};

export type HumanTransferConfig = {
  enabled: boolean;
  instructions: string;
  transfer_reasons: TransferReason[];
  enable_ivr_input: boolean;
  transfer_summary_instructions: string;
  custom_transfer_code?: CustomTransferCode;
};

export type RecordingConfig = {
  record_audio: boolean;
  save_chat_history: boolean;
  redact_pii: boolean;
  recording_url_expiry_seconds?: number;
};

export const SECONDS_PER_MINUTE = 60;
export const SECONDS_PER_HOUR = 3600;
export const SECONDS_PER_DAY = 86400;

export const MIN_RECORDING_URL_EXPIRY_SECONDS = SECONDS_PER_HOUR; // 1 hour
export const MAX_RECORDING_URL_EXPIRY_SECONDS = SECONDS_PER_DAY * 7; // 7 days

export const RECORDING_URL_EXPIRY_PRESETS = [
  { value: SECONDS_PER_HOUR, label: '1 hour' },
  { value: SECONDS_PER_DAY, label: '24 hours' },
  { value: SECONDS_PER_DAY * 7, label: '7 days' },
] as const;

export type TimeUnit = 'minutes' | 'hours' | 'days';

// actions attached to agents are fundamentally different
export type AgentActionConfig = LLMAction & {
  is_available_to_llm: boolean;
};

export enum AgentApprovalDepartments {
  OPERATIONS = 'operations',
}

export enum AgentApprovalStatus {
  NONE = 'none',
  PENDING = 'pending',
  APPROVED = 'approved',
}

export type AgentUserApproval = {
  date: string;
  user_id: string;
  user_name: string;
};

export type AgentApprovalDepartment = {
  department: string;
  approval_threshold_count: number;
  current_approval_count: number;
  approvals: AgentUserApproval[];
};

export type AgentApproval = {
  status: AgentApprovalStatus;
  departments: AgentApprovalDepartment[];
  approval_requested_by_id: string;
  approval_requested_by_name: string;
};

export type AgentTemplate = {
  agent_type: AgentType;
  agent_approval_config: Record<string, any>;
  created_at: number;
  description: string;
  id: string;
  draft_agent_id: string;
  live_agent_id: string;
  name: string;
  org_id: string;
  session_analysis_config?: SessionAnalysisConfig;
  updated_at: number;
  user_id: string;
  // Optional team field (added for team scoping) - foreign key ID
  team?: string | null;

  //latest version - temporary until we have local storage etc
  latest_version: string;

  // Approval system for multi-admin approval flow
  approval_info?: AgentApproval;

  is_an_experiment_active: boolean;
};

export interface GetAgentTemplatesResponse {
  agent_templates: AgentTemplate[];
  pagination: PaginationInfo;
}

// STT provider support per language
export interface STTLanguageSupportItem {
  code: string;
  supported_stt_providers: string[] | null; // null = all providers supported
}

export interface GetSTTLanguageSupportResponse {
  languages: STTLanguageSupportItem[];
}

/**
 * BlockNote document data structure for storage/API layer.
 * Uses AppPartialBlock from our custom BlockNote schema for proper typing.
 */
export interface BlockNote {
  name: string;
  blocks: AppPartialBlock[];
  has_diff_changes: boolean;
}

// Extended scenario type to support shared-policy metadata injected by backend
export interface ScenarioBlockNote extends BlockNote {
  is_shared?: boolean;
  template_id?: string;
  version_id?: string;
}

export enum SystemPromptStatus {
  PROCESSING = 'processing',
  PENDING_POLICY_QUESTIONS = 'pending_policy_questions',
  REVIEWING_POLICY_ANSWERS = 'reviewing_policy_answers',
  PENDING_MARKDOWN_DIFFS = 'pending_markdown_diffs',
  COMPLETED = 'completed',
  COMPLETED_SEEN = 'completed_seen',
  ERROR = 'error',
  NONE = 'none',
}

export enum ContradictionStatus {
  PROCESSING = 'processing',
  COMPLETED = 'completed',
  ERROR = 'error',
  NONE = 'none',
}

export enum EditActions {
  SAVED = 'saved',
  PUBLISHED = 'published',
  NEW_VERSION = 'new_version',
}

export enum AgentMemoryStatusIndicator {
  FULL = 'full',
  LOW = 'low',
  HIGH = 'high',
}

export type Agent = {
  id: string;
  agent_template: AgentTemplate;
  version: number | null;
  llm_model: ModelConfig | LLMOptions; // Support both for backward compatibility during migration
  // One-line description of this version (blank on drafts)
  commit_message?: string;

  // Health status
  agent_memory_status?: AgentMemoryStatusIndicator;

  // User logs
  user_logs?: {
    last_locked_by_id: string;
    last_locked_by_name: string;
    last_locked_date: string;
    last_edited_by_id: string;
    last_edited_by_name: string;
    last_edited_date: string;
    last_published_by_id: string;
    last_published_by_name: string;
    last_published_date: string;
  };

  // Policy
  system_prompt: string;
  human_transfer_config: HumanTransferConfig;
  close_ticket_config: CloseTicketConfig;

  // Reasoning agent specific
  output_schema: Record<string, any> | null;
  llm_reasoning_schema: Record<string, any> | null;

  // Code generation
  initialization_code: string;
  post_conversation_code: string;
  // When present, indicates whether the code is inline or resolved from a shared library reference
  post_conversation_source?: PostConversationSource;
  // Read-only metadata about the attached shared code version (when source is 'ref')
  post_conversation_code_ref?: PostConversationCodeRef;
  // Read-only metadata for attached executable code blocks (plural)
  executable_code_block_refs?: ExecutableCodeBlockRefMeta[];
  // Present on pull-latest responses to indicate if an update occurred and the version transition
  post_conversation_pull_latest?: boolean;
  post_conversation_prev_version_id?: string;
  post_conversation_new_version_id?: string;
  preprocessing_code: string;
  postprocessing_code: string;

  // RAG configuration
  rag_config: RAGConfig;
  repeat_session_config?: RepeatSessionConfig;

  // MCP configuration (dev mode only UI)
  mcp_config?: MCPConfig;

  // Schema configurations
  variable_store_schema: Record<string, any> | null;
  initialization_schema: Record<string, any> | null;

  // Agent identities
  identity_config: IdentityConfig;
  welcome_message_config: WelcomeMessageConfig;
  boosted_words: string[];

  // Version-level configs (moved from AgentTemplate)
  recording_config: RecordingConfig;
  session_analysis_config?: SessionAnalysisConfig;

  //delay config
  min_delay_after_user: number;
  min_delay_after_agent: number;

  //inactivity config
  inactivity_config?: InactivityConfig;

  initial_speaker: BeginConversationType;

  // Voice configuration for voice agents
  voice_config?: VoiceConfig;

  // Guardrails and actions
  guardrails: Guardrail[];
  actions: AgentActionConfig[];

  // Timestamps, updated by and metadata
  created_at: number;
  updated_at: number;
  metadata: Record<string, any>;

  // Reasoning actions (self-referential)
  reasoning_actions?: Agent[];

  // Available in Agent Template
  name: string;
  description: string;
  agent_type: AgentType;

  executable_code_blocks: ExecutableCode[];

  // is public or private
  is_public: boolean;

  // manages published version (always 1)
  is_live: boolean;
  is_draft: boolean;

  // Manages agent state in agent details
  live_agent_id: string;
  draft_agent_id: string;

  // Approval system for multi-admin approval flow
  approval_info?: AgentApproval;

  policies?: {
    has_policy_changes: boolean;
    has_unsaved_changes: boolean;
    diffs: PolicyDiff[];
    contradictions: PolicyContradiction;
    system_prompt_status: SystemPromptStatus;
    contradiction_status: ContradictionStatus;
    supporting_docs: BlockNote[];
    scenarios: ScenarioBlockNote[];
    brand: BlockNote;
    rules: BlockNote;
    overrides: BlockNote;
    new_imports?: MarkdownImportItem[];
  };
  policy_questions: { question: string; answer: string }[];
  policy_questions_status?: 'processing' | 'none' | 'completed' | 'pending';
  experiment: ExperimentOverview;

  staged_changes?: {
    initialization_code?: string;
    initialization_schema?: Record<string, any>;
    post_conversation_code?: string;
    code_block?: Record<string, StagedExecutableCode>;
    variable_store_schema?: Record<string, any>;
  };

  // Sectional system prompt configuration
  system_prompt_config?: SystemPromptConfig;

  // Shared policies provided separately for client-side merge (UI only)
  shared_policy_attachments?: SharedPolicyAttachment[];
  shared_spc_scenarios_preview?: SystemPromptScenario[];
  last_prompt_build_log_id?: string;
};

export type ExecutableCode = {
  code: string;
  input_schema: Record<string, any>; // json schema
  description: string;
  is_active: boolean;
  name: string;
  timeout_ms?: number;
};

export type StagedExecutableCode = {
  code?: string;
  input_schema?: Record<string, any>;
};

// Sectional prompt config types (mirror backend schema)
export type SystemPromptScenario = {
  id: string;
  name: string;
  scenario_prompt: string;
  allowed_tools: string[];
  summary: string;
  runtime_condition_expr?: string;
};

export type SystemPromptConfig = {
  enabled: boolean;
  base_prompt: string;
  always_on_tools: string[];
  scenarios: SystemPromptScenario[];
  classifier_primary_model: string | null;
  classifier_backup_model: string | null;
  enable_classifier_hedging: boolean;
  classifier_hedging_delay_ms: number;
};

// Shared policies attachments (client-merge helpers)
export type SharedPolicyResolvedVersion = {
  id: string;
  version: number;
  name?: string;
  blocks: any[];
};

export type SharedPolicyAttachment = {
  template_id: string;
  template_name: string;
  pinned_version_id: string | null;
  resolved_version: SharedPolicyResolvedVersion;
};

export type ChatWidgetProps = {
  position?: string;
  company_name?: string;
  primary_color?: string;
  text_color?: string;
  welcome_message?: string;
  org_id?: string;
  agent_id?: string;
};

export enum SortBy {
  NAME = 'name',
  AGENT_TYPE = 'agent_type',
  UPDATED_AT = 'updated_at',
}

export enum SortOrder {
  DESC = 'desc',
  ASC = 'asc',
}

export interface AgentFilter {
  keywords?: string[];
  page: number;
  items_per_page: number;
  sort_by: SortBy;
  sort_order: SortOrder;
  team_id?: string;
}

export interface AgentVoicesFilter {
  provider?: VoiceProvider | null;
  gender?: Gender | null;
}

// Voice object interface based on the provided example
export interface AgentVoice {
  id: string;
  sample_audio_presigned_url: string;
  name: string;
  description: string;
  provider: VoiceProvider;
  provider_voice_id: string;
  gender: Gender;
  sample_audio_url: string;
  is_active: boolean;
  org_id: string;
  created_at: string;
  updated_at: string;
}

export interface ExperimentOverview {
  is_in_experiment: boolean;
  traffic_percentage: number;
}

export interface Experiment {
  id: string;
  agent_template_id: string;
  name: string;
  control_agent: Variant;
  description: string;
  variants: Variant[];
  status: ExperimentStatus;
  experiment_id: string;
}

export enum ExperimentStatus {
  NOT_STARTED = 'not_started',
  RUNNING = 'running',
  INACTIVE = 'inactive',
}

export interface GetExperimentsResponse {
  active_experiments: Experiment[];
  inactive_experiments: Experiment[];
  all_agents: ExperimentAgent[];
}

export interface ExperimentAgent {
  id: string;
  version: string;
}

export interface Variant {
  agent_id: string;
  percentage: number;
}

export interface ContradictingFactBlockNote {
  block_note_id: string;
  scenario_name: string;
  exact_string_match: string;
}

export interface ContradictionResponse {
  contradiction: string;
  contradicting_facts: ContradictingFactBlockNote[];
}

export interface PolicyContradiction {
  contradictions: ContradictionResponse[];
  confusion_rating: number;
  notes: string;
}

// Updated interface to reflect new backend structure for markdown diffs
export interface PolicyDiff {
  // IDs of blocks that should be removed from the policy (rendered in red)
  old_block_ids: string[];

  // IDs of new blocks that were created (rendered in green)
  new_block_ids: string[];

  // File path where the change occurred
  file: string;

  // Folder path where the change occurred
  folder: string;

  new_markdown: string;
}

export interface RunCodeBlockResponse {
  status_code: number;
  data: any;
  error?: string;
  duration?: number;
}

export interface AgentVersionResponse {
  id: string;
  is_live: boolean;
  agent_template: {
    id: string;
    name: string;
    live_agent_id: string;
  };
  version: number | null;
  commit_message?: string;
  experiment: {
    is_in_experiment: boolean;
    traffic_percentage: number;
  };
  updated_at: Date;
  last_locked_by_id: string;
  last_locked_by_name: string;
  last_locked_date: string;
  last_edited_by_id: string;
  last_edited_by_name: string;
  last_edited_date: string;
  last_published_by_id: string;
  last_published_by_name: string;
  last_published_date: string;
  has_policy_changes: boolean;
  ticket_count?: number;
}

export enum AgentVersionUpdatedBy {
  SYSTEM_UPDATE = 'System update',
}

export interface AgentVersionsResponse {
  agents: AgentVersionResponse[];
  pagination: Pagination;
}

export interface DiffSection {
  title: string;
  description?: string;
  folder: string;
  file: string;
  section: string;
  original: string;
  modified: string;
  devOnly?: boolean;
}

export interface DiffSectionConfig {
  key: string;
  title: string;
  description?: string;
  folder: string;
  file: string;
  section: string;
  devOnly?: boolean;
  showInDiff?: boolean;
  agent_types?: AgentType[];
}

// Policy-specific config with constrained keys for type-safe access to Agent.policies
export type PolicyKey =
  | AgentDetailFiles.BRAND
  | AgentDetailFiles.RULES
  | AgentDetailFiles.OVERRIDES;
export interface PolicyDiffConfig extends Omit<DiffSectionConfig, 'key'> {
  key: PolicyKey;
}

export type SMSConfig = {
  enabled: boolean;
  send_on_call_start: boolean;
  call_start_sms_instructions: string;
  send_if_unanswered: boolean;
  unanswered_sms_instructions: string;
  send_if_answered: boolean;
  answered_sms_instructions: string;
};

export enum SentimentCategory {
  VERY_HAPPY = 'very_happy',
  HAPPY = 'happy',
  NEUTRAL = 'neutral',
  UNHAPPY = 'unhappy',
}

export enum ResolutionStatus {
  RESOLVED = 'resolved',
  ABANDONED = 'abandoned',
  NOT_APPLICABLE = 'not_applicable',
}

export type SessionAnalysisConfig = {
  sentiment_categories: Record<SentimentCategory, string>;
  resolution_statuses: Record<ResolutionStatus, string>;
};

export type VoicemailConfig = {
  enabled: boolean;
  instructions: string;
};

export enum ImportItemKind {
  SCENARIO = 'scenario',
  SUPPORTING_DOCS = 'supporting_docs',
  RULES = 'rules',
  BRAND = 'brand',
}

export interface MarkdownImportItem {
  name: string;
  kind: ImportItemKind;
  markdown: string;
}

export enum ChangeLogEventType {
  VERSION_PUBLISHED = 'VERSION_PUBLISHED',
  EXPERIMENT_EVENT = 'EXPERIMENT_EVENT',
  MANUAL_NOTE = 'MANUAL_NOTE',
}

export interface ChangeLog {
  id: string;
  agent_template: string;
  agent_version: string | null;
  event_type: ChangeLogEventType;
  title: string;
  body: string;
  metadata: Record<string, unknown>;
  created_by_id: string;
  created_by_name: string;
  created_at: number; // ms epoch
}

export interface PaginatedChangeLogs {
  change_logs: ChangeLog[];
  pagination: PaginationInfo;
}
