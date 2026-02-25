import { LLMOptions } from '@/app/(dashboard)/agents/types';

export const LLMOptionsList = [
  {
    value: LLMOptions.CLAUDE_4_5_OPUS,
    label: 'Claude 4.5 Opus',
  },
  {
    value: LLMOptions.CLAUDE_4_OPUS,
    label: 'Claude 4 Opus',
  },
  {
    value: LLMOptions.CLAUDE_4_5_SONNET,
    label: 'Claude 4.5 Sonnet',
  },
  {
    value: LLMOptions.CLAUDE_4_SONNET,
    label: 'Claude 4 Sonnet',
  },
  {
    value: LLMOptions.CLAUDE_3_7_SONNET,
    label: 'Claude 3.7 Sonnet',
  },
  {
    value: LLMOptions.CLAUDE_3_5_SONNET,
    label: 'Claude 3.5 Sonnet',
  },
  {
    value: LLMOptions.CLAUDE_3_HAIKU,
    label: 'Claude 3 Haiku',
  },
  {
    value: LLMOptions.GPT_4O,
    label: 'GPT-4o',
  },
  {
    value: LLMOptions.GPT_4O_MINI,
    label: 'GPT-4o Mini',
  },
  {
    value: LLMOptions.GPT_5,
    label: 'GPT-5',
  },
  {
    value: LLMOptions.GPT_5_MINI,
    label: 'GPT-5 Mini',
  },
  {
    value: LLMOptions.GPT_5_NANO,
    label: 'GPT-5 Nano',
  },
  {
    value: LLMOptions.GPT_5_1,
    label: 'GPT-5.1',
  },
  {
    value: LLMOptions.GPT_5_1_PRIORITY,
    label: 'GPT-5.1 Priority',
  },
  {
    value: LLMOptions.GPT_5_2,
    label: 'GPT-5.2',
  },
  {
    value: LLMOptions.GPT_5_2_PRIORITY,
    label: 'GPT-5.2 Priority',
  },
  {
    value: LLMOptions.OPENAI_REALTIME,
    label: 'OpenAI Realtime',
  },
  {
    value: LLMOptions.GEMINI_2_FLASH,
    label: 'Gemini 2 Flash',
  },
  {
    value: LLMOptions.GEMINI_2_5_PRO,
    label: 'Gemini 2.5 Pro',
  },
  {
    value: LLMOptions.GEMINI_2_5_FLASH,
    label: 'Gemini 2.5 Flash',
  },
  {
    value: LLMOptions.GPT_4_1,
    label: 'GPT-4.1',
  },
  {
    value: LLMOptions.GPT_4_1_MINI,
    label: 'GPT-4.1 Mini',
  },
  {
    value: LLMOptions.GPT_4_1_PRIORITY,
    label: 'GPT-4.1 Priority',
  },
  {
    value: LLMOptions.GPT_4_1_MINI_PRIORITY,
    label: 'GPT-4.1 Mini Priority',
  },
  {
    value: LLMOptions.GPT_4_1_NANO,
    label: 'GPT-4.1 Nano',
  },
  {
    value: LLMOptions.CLAUDE_4_5_HAIKU,
    label: 'Claude 4.5 Haiku',
  },
] as const;
