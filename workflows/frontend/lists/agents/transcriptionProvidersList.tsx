import { TranscriptionService } from '@/app/(dashboard)/agents/types';

interface TranscriptionProvider {
  value: TranscriptionService;
  label: string;
  description: string;
  supportsPrompt: boolean;
}

export const transcriptionProvidersList: TranscriptionProvider[] = [
  {
    value: TranscriptionService.DEEPGRAM,
    label: 'Deepgram',
    description: 'Fast and accurate speech-to-text',
    supportsPrompt: false,
  },
  {
    value: TranscriptionService.GPT_4O_TRANSCRIBER,
    label: 'GPT-4o Transcriber',
    description: "OpenAI's GPT-4o model for transcription",
    supportsPrompt: true,
  },
  {
    value: TranscriptionService.GPT_4O_MINI_TRANSCRIBER,
    label: 'GPT-4o Mini Transcriber',
    description: 'Lightweight GPT-4o model for transcription',
    supportsPrompt: true,
  },
  {
    value: TranscriptionService.GLADIA,
    label: 'Gladia',
    description: 'Multi-language speech-to-text',
    supportsPrompt: false,
  },
  {
    value: TranscriptionService.CARTESIA,
    label: 'Cartesia (Ink Whisper)',
    description: 'Accurate multilingual speech-to-text',
    supportsPrompt: false,
  },
  {
    value: TranscriptionService.ELEVEN_SCRIBE,
    label: 'ElevenLabs Scribe v2',
    description: 'Ultra low-latency multilingual speech-to-text',
    supportsPrompt: false,
  },
];
