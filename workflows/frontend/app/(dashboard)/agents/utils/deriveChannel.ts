import { Agent, AgentType, Channel } from '../types';

// Given an agent and the current UI channel, return the channel to use for fetch/update calls.
// - For Voice-only agents, always use voice
// - For Chat-only agents, always use chat
// - For Multi-modal agents, preserve the current selection
export const deriveFetchChannel = (agent: Agent | null | undefined, current: Channel): Channel => {
  if (agent?.agent_type === AgentType.VOICE) return Channel.VOICE;
  if (agent?.agent_type === AgentType.CHAT) return Channel.CHAT;
  return current;
};
