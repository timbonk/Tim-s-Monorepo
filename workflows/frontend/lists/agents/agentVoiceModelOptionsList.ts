import { VoiceProvider } from '@/app/(dashboard)/agents/types';

export const DEFAULT_VOICE_MODEL_OPTION = '__provider_default__';

export type VoiceModelOption = {
  label: string;
  value: string;
};

// Keep in sync with shared/enums/tts_model_support.py.
export const agentVoiceModelOptionsByProvider: Record<VoiceProvider, VoiceModelOption[]> = {
  [VoiceProvider.ELEVENLABS]: [
    { label: 'eleven_v3 (alpha)', value: 'eleven_v3' },
    { label: 'eleven_flash_v2_5', value: 'eleven_flash_v2_5' },
    { label: 'eleven_turbo_v2', value: 'eleven_turbo_v2' },
    { label: 'eleven_multilingual_v2', value: 'eleven_multilingual_v2' },
  ],
  [VoiceProvider.OPENAI]: [
    { label: 'tts-1', value: 'tts-1' },
    { label: 'tts-1-hd', value: 'tts-1-hd' },
    { label: 'gpt-4o-mini-tts', value: 'gpt-4o-mini-tts' },
  ],
  [VoiceProvider.CARTESIA]: [
    { label: 'sonic-3', value: 'sonic-3' },
    { label: 'sonic-3-latest', value: 'sonic-3-latest' },
  ],
  [VoiceProvider.GEMINI]: [
    { label: 'gemini-2.5-flash-preview-tts', value: 'gemini-2.5-flash-preview-tts' },
  ],
  [VoiceProvider.ORPHEUS]: [
    { label: 'canopylabs/orpheus-3b-0.1-ft', value: 'canopylabs/orpheus-3b-0.1-ft' },
  ],
  [VoiceProvider.ACTUALIZE]: [{ label: 'faseeh-mini-v1-preview', value: 'faseeh-mini-v1-preview' }],
};
