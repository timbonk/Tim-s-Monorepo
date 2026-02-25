import { AgentKey } from '@/app/(dashboard)/agents/types';

export const cleanJsonOutput = (key: string, obj: any, fieldsToIgnore: string[] = []): string => {
  if (!obj) return '';

  // Create a deep copy to avoid modifying the original
  let cleaned = JSON.parse(JSON.stringify(obj));

  // Remove specified fields
  fieldsToIgnore.forEach((field) => {
    delete cleaned[field];
  });

  // Define key mappings for different sections
  const keyMappings: Record<string, Record<string, string>> = {
    // Voice Configuration
    [AgentKey.VOICE_CONFIG]: {
      language: 'Language',
      allow_keypad_input_tool: 'Allow Keypad Input',
      allow_send_sms_tool: 'Allow SMS',
      dtmf_config: 'DTMF Configuration',
      should_transfer_using_sip_refer: 'Use SIP Refer for Transfers',
    },

    // Recording Configuration
    [AgentKey.RECORDING_CONFIG]: {
      record_audio: 'Record Audio',
      save_chat_history: 'Save Chat History',
      redact_pii: 'Redact PII',
    },

    // Identity Configuration
    [AgentKey.IDENTITY_CONFIG]: {
      strategy: 'Routing Strategy',
      identities: 'Agent Identities',
      probabilities: 'Routing Probabilities',
      custom_code: 'Custom Routing Code',
    },

    // Identity Properties
    [AgentKey.IDENTITIES]: {
      agent_name: 'Agent Name',
      voice_settings: 'Voice Settings',
      voice_model: 'Voice Model',
      gender: 'Gender',
      timezone: 'Timezone',
    },

    // Voice Settings
    [AgentKey.VOICE_SETTINGS]: {
      voice_speed: 'Voice Speed',
      voice_name: 'Voice Name',
    },

    // Welcome Message Config
    [AgentKey.WELCOME_MESSAGE_CONFIG]: {
      instructions: 'Additional Instructions',
      use_variation: 'Use Smart Variations',
    },

    // Welcome Messages
    [AgentKey.WELCOME_MESSAGES]: {
      text: 'Message',
      delay: 'Delay (seconds)',
    },

    // Transfer Configuration
    [AgentKey.HUMAN_TRANSFER_CONFIG]: {
      enabled: 'Enable Transfers',
      instructions: 'Transfer Instructions',
      transfer_reasons: 'Transfer Reasons',
      enable_ivr_input: 'Enable IVR Input',
    },

    // Transfer Reasons
    [AgentKey.TRANSFER_REASONS]: {
      name: 'Transfer Reason Name',
      description: 'Transfer Reason Description',
      phone_number: 'Phone Number',
      ivr_input: 'IVR Input',
    },

    // Close Ticket Configuration
    [AgentKey.CLOSE_TICKET_CONFIG]: {
      enabled: 'Enable Ticket Closing',
      instructions: 'Closing Instructions',
      close_reasons: 'Close Reasons',
    },

    // RAG Configuration
    [AgentKey.RAG_CONFIG]: {
      final_doc_count: 'Final Document Count',
      kb_configs: 'Knowledge Base Configurations',
    },

    // Knowledge Base Config
    [AgentKey.KB_CONFIGS]: {
      kb_id: 'Knowledge Base ID',
      num_docs: 'Number of Documents',
      priority: 'Priority',
    },

    // Actions
    [AgentKey.ACTIONS]: {
      is_available_to_llm: 'Available to LLM',
    },

    // Code Blocks
    [AgentKey.CODE_BLOCKS]: {
      code: 'Code',
      input_schema: 'Input Schema',
      description: 'Description',
      is_active: 'Active',
      name: 'Name',
    },

    // Inactivity Configuration
    [AgentKey.INACTIVITY_CONFIG]: {
      enabled: 'Enable Inactivity Handling',
      steps: 'Inactivity Steps',
      close_at_end: 'Close at End',
    },

    // Inactivity Steps
    [AgentKey.STEPS]: {
      timeout: 'Timeout Duration',
      sample_messages: 'Sample Messages',
    },

    // Policy Related
    [AgentKey.POLICIES_BRAND]: {
      supporting_docs: 'Supporting Docs',
      scenarios: 'Scenarios',
      brand: 'Brand',
      rules: 'Rules',
      overrides: 'Overrides',
    },

    // Voicemail Configuration
    [AgentKey.VOICEMAIL_CONFIG]: {
      enabled: 'Enabled',
      instructions: 'Instructions',
    },

    // SMS Configuration
    [AgentKey.SMS_CONFIG]: {
      enabled: 'SMS Enabled',
      send_on_call_start: 'Send on Call Start',
      call_start_sms_instructions: 'Call Start Instructions',
      send_if_unanswered: 'Send if Unanswered',
      unanswered_sms_instructions: 'Unanswered Instructions',
      send_if_answered: 'Send if Answered',
      answered_sms_instructions: 'Answered Instructions',
    },
  };

  // Function to recursively transform object keys
  const hiddenVoiceSettingsKeys = ['voice_id', 'voice_provider']; // Add more keys to hide as needed
  const transformKeys = (obj: any, mappings: Record<string, string>, parentKey?: string): any => {
    if (Array.isArray(obj)) {
      return obj.map((item) => {
        if (typeof item === 'object' && item !== null) {
          let nestedKey = key;
          if (key === AgentKey.IDENTITY_CONFIG) {
            nestedKey = AgentKey.IDENTITIES;
          } else if (key === AgentKey.HUMAN_TRANSFER_CONFIG) {
            nestedKey = AgentKey.TRANSFER_REASONS;
          } else if (key === AgentKey.WELCOME_MESSAGE_CONFIG) {
            nestedKey = AgentKey.WELCOME_MESSAGES;
          }
          return transformKeys(item, keyMappings[nestedKey] || mappings, nestedKey);
        }
        return item;
      });
    }
    if (obj && typeof obj === 'object') {
      const transformed: any = {};
      for (const [k, v] of Object.entries(obj)) {
        // Special handling for voice_settings inside identities
        if (
          parentKey === AgentKey.IDENTITIES &&
          k === 'voice_settings' &&
          typeof v === 'object' &&
          v !== null
        ) {
          const filteredVoiceSettings: any = {};
          for (const [vk, vv] of Object.entries(v)) {
            if (!hiddenVoiceSettingsKeys.includes(vk)) {
              filteredVoiceSettings[keyMappings[AgentKey.VOICE_SETTINGS][vk] || vk] = vv;
            }
          }
          transformed[mappings[k] || k] = filteredVoiceSettings;
        } else {
          const newKey = mappings[k] || k;
          transformed[newKey] = transformKeys(v, mappings, k);
        }
      }
      return transformed;
    }
    return obj;
  };

  // Function to recursively filter allowed keys
  const filterAllowedKeysDeep = (obj: any, allowedKeys: string[]): any => {
    if (Array.isArray(obj)) {
      return obj.map((item) => filterAllowedKeysDeep(item, allowedKeys));
    }
    if (obj && typeof obj === 'object') {
      const filtered: Record<string, any> = {};
      for (const k of Object.keys(obj)) {
        if (allowedKeys.includes(k)) {
          filtered[k] = filterAllowedKeysDeep(obj[k], allowedKeys);
        }
      }
      return filtered;
    }
    return obj;
  };

  // Special handling for voice_config
  if (key === AgentKey.VOICE_CONFIG && typeof cleaned === 'object' && cleaned !== null) {
    const allowedKeys = Object.keys(keyMappings[AgentKey.VOICE_CONFIG]);
    cleaned = filterAllowedKeysDeep(cleaned, allowedKeys);
    cleaned = transformKeys(cleaned, keyMappings[AgentKey.VOICE_CONFIG]);
    return JSON.stringify(cleaned, null, 2);
  }

  // Apply key transformations if mappings exist for this section
  if (keyMappings[key]) {
    cleaned = transformKeys(cleaned, keyMappings[key]);
  }

  // Special handling for code blocks
  if (key === AgentKey.CODE_BLOCKS && Array.isArray(cleaned)) {
    cleaned = cleaned.map((block: any) => {
      if (block.Code && typeof block.Code === 'string') {
        // Ensure code is a multi-line for line-by-line diff
        block.Code = block.Code.split('\n');
      }
      return block;
    });
  } else if (key === AgentKey.ACTIONS && Array.isArray(cleaned)) {
    // Only show the name of each action
    cleaned = cleaned.map((action: any) => action.name).filter(Boolean);
    // Convert to a pretty string for the diff viewer
    return JSON.stringify(cleaned, null, 2);
  } else if (key === AgentKey.VARIABLE_STORE_SCHEMA && cleaned) {
    // Special handling for variable_store_schema
    try {
      return JSON.stringify(cleaned, null, 2);
    } catch {
      return String(cleaned);
    }
  } else if (
    (key === AgentKey.INITIALIZATION_CODE || key === AgentKey.POST_CONVERSATION_CODE) &&
    typeof cleaned === 'string'
  ) {
    // Special handling for code blocks
    // Normalise the code by:
    // 1. Removing lines that are only whitespace
    // 2. Trimming trailing whitespace (keep leading indentation)
    const normalised = cleaned
      .split('\n')
      .map((l) => l.replace(/\s+$/g, '')) // trim only end-of-line spaces/tabs
      .filter((l) => l.trim().length > 0) // drop blank lines
      .join('\n');

    return normalised;
  }

  // Special handling for boosted_words
  if (key === AgentKey.BOOSTED_WORDS && Array.isArray(cleaned)) {
    return cleaned.join('\n');
  }

  // Convert to string with indentation
  const jsonStr = JSON.stringify(cleaned, null, 2);

  // Remove empty lines, trim whitespace, and remove trailing commas
  return jsonStr
    .split('\n\n')
    .map((line) => line.trim())
    .filter((line) => line.length > 0)
    .map((line) => {
      // Remove trailing comma if it's the last property in an object
      if (line.endsWith(',') && !line.includes('[')) {
        return line.slice(0, -1);
      }
      return line;
    })
    .join('\n');
};
