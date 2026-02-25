import {
  AgentDetailFiles,
  AgentDetailFileSection,
  AgentDetailFolders,
  AgentKey,
  DiffSectionConfig,
  PolicyDiffConfig,
} from './types';
import {
  AgentFilter,
  SortBy,
  SortOrder,
  TransferReason,
  AgentType,
  CustomTransferCode,
} from './types';

export const DEMO_WEBSITE_INDIVIDUAL_AGENT_BASE_URL =
  process.env.NODE_ENV === 'development'
    ? 'http://localhost:3001/agent'
    : 'https://demo.gigaml.com/agent';

export const DEFAULT_AGENTS_TABLE_FILTER: AgentFilter = {
  page: 1,
  items_per_page: 50,
  keywords: [],
  sort_by: SortBy.UPDATED_AT,
  sort_order: SortOrder.DESC,
};

export const DEFAULT_TRANFER_REASON: TransferReason = {
  name: '',
  description: '',
  phone_number: '',
};

export const DEFAULT_CUSTOM_TRANSFER_CODE: CustomTransferCode = {
  enabled: false,
  code: '',
};

export const DEFAULT_CUSTOM_TRANSFER_CODE_TEMPLATE = `# Custom transfer routing logic
#
# Available context variables:
#   - selected_reason_name: str (the reason the LLM picked)
#   - available_reasons: List[dict] (all configured transfer reasons)
#   - from_number: str | None (caller's phone number)
#   - to_number: str | None (called number)
#   - end_user_id: str | None (end user ID)
#   - language: str (agent language, e.g., "en-US", "es")
#   - Any custom variables from Global Variables (e.g., customer_tier, is_premium)
#
# Available imports: json, httpx, asyncio
# Timeout: 3 seconds
#
# Return format:
#   # Proceed with transfer:
#   return {"store_updates": {"reason": "name", "phone_number": "+1234567890", "ivr_input": "1"}}
#   
#   # Reject transfer (agent continues conversation):
#   return {"store_updates": {"transfer_status": "rejected", "reason": "Explanation for the agent"}}
#   
#   # Use LLM's default choice:
#   return {"store_updates": {}}

# Example: Check business hours before transferring
import datetime
current_hour = datetime.datetime.now().hour
if current_hour >= 22 or current_hour < 8:  # Outside 8am-10pm
    return {
        "store_updates": {
            "transfer_status": "rejected",
            "reason": "Outside business hours. Continue helping the customer directly."
        }
    }

# Example: Route SF callers to SF office
if from_number and from_number.startswith("+1415"):
    return {
        "store_updates": {
            "reason": "sf_office",
            "phone_number": "+14155551234",
        }
    }

# Use LLM's default choice
return {"store_updates": {}}
`;

export const DEFAULT_JSON_SCHEMA_TEMPLATE = {
  type: 'object',
  properties: {},
  required: [],
};

export const DEFAULT_CODE_BLOCK_CODE_TEMPLATE = `# Refer to 'https://docs.gigaml.com/4K0ngGwBJ6wtOdANZAix' for additional examples and details

# Initialize or process your global variables based on the logic required
store_updates = dict()  # Type: dict (flat, 1-level deep)
assistant_message: str = ""        # Type: str (usually a status or response message)


# Add your custom code here


# Return a dictionary in the following format (required)
return {
    "store_updates": store_updates, # Partial or full global variables (flat JSON schema - 1 level deep)
    "assistant_message": assistant_message # Full API response or custom code response (string)
}`;

export const DIFF_SECTION_CONFIG: DiffSectionConfig[] = [
  {
    key: AgentKey.POLICIES_BRAND,
    title: 'Brand',
    folder: AgentDetailFolders.POLICIES,
    file: AgentDetailFiles.BRAND,
    section: '',
    showInDiff: true,
    description: 'Brand messaging and tone settings',
  },
  {
    key: AgentKey.POLICIES_RULES,
    title: 'Rules',
    folder: AgentDetailFolders.POLICIES,
    file: AgentDetailFiles.RULES,
    section: '',
    showInDiff: true,
    description: 'Agent rules and guidelines',
  },
  {
    key: AgentKey.POLICIES_OVERRIDES,
    title: 'Overrides',
    folder: AgentDetailFolders.POLICIES,
    file: AgentDetailFiles.OVERRIDES,
    section: '',
    devOnly: true,
    showInDiff: true,
    description: 'Policy override settings',
  },
  {
    key: AgentKey.POLICIES_SCENARIOS,
    title: 'Policy Scenarios',
    folder: AgentDetailFolders.POLICY_SCENARIOS,
    file: AgentDetailFiles.SCENARIOS,
    section: '',
    showInDiff: true,
    description: 'Policy scenario configurations',
  },
  {
    key: AgentKey.POLICIES_SUPPORTING_DOCS,
    title: 'Supporting Documents',
    folder: AgentDetailFolders.POLICY_SUPPORTING_DOCS,
    file: AgentDetailFiles.SUPPORTING_DOCS,
    section: '',
    showInDiff: true,
    description: 'Supporting documentation',
  },
  {
    key: AgentKey.VOICE_CONFIG,
    title: 'Voice Configuration',
    folder: AgentDetailFolders.PERSONALIZATION,
    file: AgentDetailFiles.PHONE,
    section: '',
    showInDiff: true,
    devOnly: false,
    description: 'Voice-specific configuration settings',
  },
  {
    key: AgentKey.VOICEMAIL_CONFIG,
    title: 'Voicemail Configuration',
    folder: AgentDetailFolders.PERSONALIZATION,
    file: AgentDetailFiles.CONVERSATION,
    section: AgentDetailFileSection.VOICEMAIL_CONFIG,
    showInDiff: true,
    description: 'Voicemail settings',
    agent_types: [AgentType.VOICE],
  },
  {
    key: AgentKey.SMS_CONFIG,
    title: 'SMS Configuration',
    folder: AgentDetailFolders.PERSONALIZATION,
    file: AgentDetailFiles.CONVERSATION,
    section: AgentDetailFileSection.SMS_CONFIG,
    showInDiff: true,
    description: 'SMS messaging settings',
    agent_types: [AgentType.VOICE],
  },
  {
    key: AgentKey.DWR_CONFIG,
    title: 'DWR Configuration',
    folder: AgentDetailFolders.PERSONALIZATION,
    file: AgentDetailFiles.CONVERSATION,
    section: AgentDetailFileSection.DWR_CONFIG,
    showInDiff: true,
    description: 'Did We Resolve (DWR) settings',
    agent_types: [AgentType.VOICE],
  },
  {
    key: AgentKey.RECORDING_CONFIG,
    title: 'Recording Configuration',
    folder: AgentDetailFolders.DEV_MODE,
    file: AgentDetailFiles.RECORDING_CONFIG,
    showInDiff: true,
    section: '',
    devOnly: true,
    description: 'Recording and chat history settings',
  },
  {
    key: AgentKey.MCP_CONFIG,
    title: 'MCP Configuration',
    folder: AgentDetailFolders.DEV_MODE,
    file: AgentDetailFiles.MCP,
    section: '',
    devOnly: true,
    showInDiff: true,
    description: 'Model Context Protocol integration settings',
    agent_types: [AgentType.CHAT, AgentType.VOICE],
  },
  {
    key: AgentKey.IDENTITY_CONFIG,
    title: 'Identity Configuration',
    folder: AgentDetailFolders.PERSONALIZATION,
    file: AgentDetailFiles.IDENTITIES,
    section: '',
    showInDiff: true,
    description: 'Agent identity and routing settings',
  },
  {
    key: AgentKey.WELCOME_MESSAGE_CONFIG,
    title: 'Welcome Message Configuration',
    folder: AgentDetailFolders.PERSONALIZATION,
    file: AgentDetailFiles.CONVERSATION,
    section: AgentDetailFileSection.WELCOME_MESSAGES,
    showInDiff: true,
    description: 'Welcome message settings and configuration',
  },
  {
    key: AgentKey.HUMAN_TRANSFER_CONFIG,
    title: 'Transfer Configuration',
    folder: AgentDetailFolders.PERSONALIZATION,
    file: AgentDetailFiles.CONVERSATION,
    section: AgentDetailFileSection.HUMAN_TRANSFER_CONFIG,
    showInDiff: true,
    description: 'Human transfer settings',
  },
  {
    key: AgentKey.CLOSE_TICKET_CONFIG,
    title: 'Close Ticket Configuration',
    folder: AgentDetailFolders.PERSONALIZATION,
    file: AgentDetailFiles.CONVERSATION,
    section: AgentDetailFileSection.CLOSE_TICKET_CONFIG,
    showInDiff: true,
    description: 'Ticket closing settings',
  },
  {
    key: AgentKey.RAG_CONFIG,
    title: 'Knowledge Base Configuration',
    folder: AgentDetailFolders.DATA_SOURCES,
    file: AgentDetailFiles.KNOWLEDGE_BASE,
    section: '',
    showInDiff: true,
    description: 'Knowledge base and document settings',
  },
  {
    key: AgentKey.ACTIONS,
    title: 'APIs',
    folder: AgentDetailFolders.DATA_SOURCES,
    file: AgentDetailFiles.APIS_OVERVIEW,
    section: '',
    showInDiff: true,
    description: 'Attached APIs overview',
  },
  {
    key: AgentKey.CODE_BLOCKS,
    title: 'Shared Code',
    folder: AgentDetailFolders.ADVANCED,
    file: AgentDetailFiles.CODE_BLOCKS,
    section: '',
    showInDiff: true,
    description: 'Shared code configuration',
  },
  {
    key: AgentKey.DELAY_CONFIG,
    title: 'Delay Configuration',
    folder: AgentDetailFolders.PERSONALIZATION,
    file: AgentDetailFiles.CONVERSATION,
    section: '',
    showInDiff: true,
    description: 'Delay timing settings',
  },
  {
    key: AgentKey.INACTIVITY_CONFIG,
    title: 'Inactivity Configuration',
    folder: AgentDetailFolders.PERSONALIZATION,
    file: AgentDetailFiles.CONVERSATION,
    section: AgentDetailFileSection.INACTIVITY_CONFIG,
    showInDiff: true,
    description: 'Inactivity handling settings',
  },
  {
    key: AgentKey.BOOSTED_WORDS,
    title: 'Boosted Words',
    folder: AgentDetailFolders.PERSONALIZATION,
    file: AgentDetailFiles.CONVERSATION,
    section: AgentDetailFileSection.SPEECH,
    showInDiff: true,
    description: 'Boosted words for agent responses',
  },
  {
    key: AgentKey.VARIABLE_STORE_SCHEMA,
    title: 'Global Variables',
    folder: AgentDetailFolders.ADVANCED,
    file: AgentDetailFiles.GLOBAL_VARIABLES,
    section: '',
    showInDiff: true,
    description: 'Global variables schema (JSON)',
  },
  {
    key: AgentKey.INITIALIZATION_CODE,
    title: 'Initialization Code',
    folder: AgentDetailFolders.ADVANCED,
    file: AgentDetailFiles.INITIALIZATION_CODE,
    section: '',
    showInDiff: true,
    description: 'Initialization code (Python)',
  },
  {
    key: AgentKey.POST_CONVERSATION_CODE,
    title: 'Post Conversation Code',
    folder: AgentDetailFolders.ADVANCED,
    file: AgentDetailFiles.POST_CONVERSATION_CODE,
    section: '',
    showInDiff: true,
    description: 'Post-conversation code (Python)',
  },
  {
    key: AgentKey.SESSION_ANALYSIS_CONFIG,
    title: 'Session Analysis Configuration',
    folder: AgentDetailFolders.PERSONALIZATION,
    file: AgentDetailFiles.SESSION_ANALYSIS_CONFIG,
    section: '',
    showInDiff: true,
    devOnly: false,
    description: 'Session analysis configuration',
  },
];

export const POLICY_CONFIG: PolicyDiffConfig[] = [
  {
    key: AgentDetailFiles.BRAND,
    title: 'Brand',
    folder: AgentDetailFolders.POLICIES,
    file: AgentDetailFiles.BRAND,
    section: '',
  },
  {
    key: AgentDetailFiles.RULES,
    title: 'Rules',
    folder: AgentDetailFolders.POLICIES,
    file: AgentDetailFiles.RULES,
    section: '',
  },
  {
    key: AgentDetailFiles.OVERRIDES,
    title: 'Overrides',
    folder: AgentDetailFolders.POLICIES,
    file: AgentDetailFiles.OVERRIDES,
    devOnly: true,
    section: '',
  },
];
