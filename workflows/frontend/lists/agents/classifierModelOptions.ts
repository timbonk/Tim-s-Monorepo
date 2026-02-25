export type ClassifierModelOption = {
  value: string;
  label: string;
};

// Align with backend ClassifierModel enum in policy_types.py
export enum ClassifierModel {
  GPT_4_1_MINI_PRIORITY = 'gpt-4.1-mini-priority',
  GPT_4_1_PRIORITY = 'gpt-4.1-priority',
  GPT_5_1_PRIORITY = 'gpt-5.1-priority',
  GPT_5_2 = 'gpt-5.2',
  GPT_5_2_PRIORITY = 'gpt-5.2-priority',
  GEMINI_2_0_FLASH = 'gemini-2.0-flash',
  CLAUDE_4_SONNET = 'claude-4-sonnet',
  QWEN3_8B_SCENARIO_CLASSIFIER = 'qwen3-8b-scenario-classifier',
}

export const DEFAULT_CLASSIFIER_PRIMARY_MODEL = ClassifierModel.GPT_4_1_MINI_PRIORITY;
export const DEFAULT_CLASSIFIER_BACKUP_MODEL = ClassifierModel.GEMINI_2_0_FLASH;
export const DEFAULT_CLASSIFIER_HEDGING_DELAY_MS = 400;

const classifierSpecificOptions: ClassifierModelOption[] = [
  {
    value: ClassifierModel.QWEN3_8B_SCENARIO_CLASSIFIER,
    label: 'Qwen3 8B Scenario Classifier (finetuned)',
  },
  {
    value: ClassifierModel.GPT_4_1_MINI_PRIORITY,
    label: 'GPT-4.1 Mini Priority',
  },
  {
    value: ClassifierModel.GPT_4_1_PRIORITY,
    label: 'GPT-4.1 Priority',
  },
  {
    value: ClassifierModel.GPT_5_1_PRIORITY,
    label: 'GPT-5.1 Priority',
  },
  {
    value: ClassifierModel.GPT_5_2,
    label: 'GPT-5.2',
  },
  {
    value: ClassifierModel.GPT_5_2_PRIORITY,
    label: 'GPT-5.2 Priority',
  },
  {
    value: ClassifierModel.GEMINI_2_0_FLASH,
    label: 'Gemini 2.0 Flash',
  },
  {
    value: ClassifierModel.CLAUDE_4_SONNET,
    label: 'Claude 4 Sonnet',
  },
];

// Filter LLMOptionsList to only include models that are also in classifierSpecificOptions (if we want strict parity)
// OR just use classifierSpecificOptions as the source of truth for the dropdown to avoid unsupported models.
// Given the requirement "have the same enums as defined in giga_support", we should likely restrict to that list.

export const ClassifierModelOptionsList: ClassifierModelOption[] = classifierSpecificOptions;
