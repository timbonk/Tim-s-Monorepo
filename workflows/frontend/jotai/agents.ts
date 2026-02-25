import { Agent, Channel } from '@/app/(dashboard)/agents/types';
import { atom } from 'jotai';
import { atomWithStorage } from 'jotai/utils';

export const isDevModeAtom = atomWithStorage<boolean>('is-dev-mode', false);
export const activeFileAtom = atom({ folder: 'data_sources', file: 'knowledge_base', section: '' });
export const selectedAgentAtom = atom<Agent | null>(null);
export const agentStateTransitionMessageAtom = atom<string | null>(null);
export const testHistoryAtom = atomWithStorage<{ [key: string]: { input: string; response: any } }>(
  'test-history',
  {},
);

// Store initialization values per agent ID
export const agentInitValuesAtom = atomWithStorage<{ [agentId: string]: Record<string, any> }>(
  'agent-init-values',
  {},
);

// Channel selection for agent detail (voice | chat)
export const selectedChannelAtom = atom<Channel>(Channel.VOICE);
// Flag to suppress autosave/diffing during channel toggle refetch
export const isChannelSwitchingAtom = atom<boolean>(false);
