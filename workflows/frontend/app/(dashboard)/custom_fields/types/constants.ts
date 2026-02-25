/**
 * Constants for custom field status filtering
 */
export const CUSTOM_FIELD_STATUS = {
  ACTIVE: 'active',
  ARCHIVED: 'archived',
} as const;

export type CustomFieldStatus = (typeof CUSTOM_FIELD_STATUS)[keyof typeof CUSTOM_FIELD_STATUS];

/**
 * Multi-step form constants for custom field dialog
 */
export enum FormStep {
  BASIC_INFO = 0,
  SCOPE = 1,
  CONFIGURATION = 2,
  ADVANCED = 3,
}

export const STEP_LABELS = {
  [FormStep.BASIC_INFO]: 'Basic Information',
  [FormStep.SCOPE]: 'Scope',
  [FormStep.CONFIGURATION]: 'Configuration',
  [FormStep.ADVANCED]: 'Advanced',
} as const;

export const TOTAL_STEPS = 3; // Base steps (without MODEL_CONFIG)
export const TOTAL_STEPS_WITH_MODEL = 4; // Total steps when MODEL_CONFIG is included

/**
 * Default JSON schema template for OBJECT field type
 */
export const DEFAULT_OBJECT_SCHEMA_TEMPLATE = `{
  "type": "object",
  "properties": {
    "field_name": {
      "type": "string",
      "description": "Description of the field"
    }
  },
  "required": ["field_name"]
}`;

/**
 * Editor mode for object field schema editing
 */
export enum SchemaEditorMode {
  JSON = 'json',
  BUILDER = 'builder',
}

/**
 * Reasoning effort levels for model configuration
 */
export enum ReasoningEffort {
  NONE = 'none',
  MINIMAL = 'minimal',
  MEDIUM = 'medium',
  HIGH = 'high',
}

/**
 * Reasoning effort options for select dropdowns
 */
export const REASONING_EFFORT_OPTIONS = [
  { value: ReasoningEffort.NONE, label: 'None' },
  { value: ReasoningEffort.MINIMAL, label: 'Minimal' },
  { value: ReasoningEffort.MEDIUM, label: 'Medium' },
  { value: ReasoningEffort.HIGH, label: 'High' },
] as const;

/**
 * Model configuration mode for custom fields
 */
export enum ModelConfigMode {
  DEFAULT = 'default',
  CUSTOM = 'custom',
}

/**
 * Available LLM models for custom field evaluation
 * Subset of LLMOptions that are supported for custom field extraction
 */
export const CUSTOM_FIELD_MODELS = [
  { value: 'gpt-5-nano', label: 'GPT-5 Nano' },
  { value: 'gpt-5-mini', label: 'GPT-5 Mini' },
  { value: 'gpt-5', label: 'GPT-5' },
  { value: 'gpt-5.1', label: 'GPT-5.1' },
  { value: 'gpt-5.2', label: 'GPT-5.2' },
  { value: 'gpt-5.2-priority', label: 'GPT-5.2 Priority' },
  { value: 'gemini-2.0-flash', label: 'Gemini 2.0 Flash' },
  { value: 'gemini-2.5-pro', label: 'Gemini 2.5 Pro' },
  { value: 'claude-4-5-sonnet', label: 'Claude 4.5 Sonnet' },
] as const;

/**
 * Model configuration mode options
 */
export const MODEL_CONFIG_MODE_OPTIONS = [
  { value: ModelConfigMode.DEFAULT, label: 'Default' },
  { value: ModelConfigMode.CUSTOM, label: 'Custom' },
] as const;
