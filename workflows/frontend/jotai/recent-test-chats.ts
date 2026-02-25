import { atomWithStorage } from 'jotai/utils';
import { useSetAtom, useAtomValue } from 'jotai';
import { useCallback } from 'react';

const SEVEN_DAYS_IN_MILLISECONDS = 7 * 24 * 60 * 60 * 1000;

export interface RecentTestChat {
  chat_id: string;
  agent_id: string;
  agent_template_id: string;
  agent_name: string;
  created_at: number;
  ttl: number;
}

interface RecentTestChatsStorage {
  chats: RecentTestChat[];
  stored_at: number;
}

const MAX_RECENT_CHATS = 10;

export const recentTestChatsAtom = atomWithStorage<RecentTestChatsStorage>('recent_test_chats', {
  chats: [],
  stored_at: Date.now(),
});

/**
 * Stores a test chat in the recent chats list
 * @param chat_id The chat/client ID from the test chat
 * @param agent_id The agent ID that was tested
 * @param agent_template_id The agent template ID that was tested
 * @param agent_name The display name of the agent
 * @param ttlMs Time to live in milliseconds, defaults to 7 days
 */
export const createStoreRecentTestChat = (
  currentStorage: RecentTestChatsStorage,
  chat_id: string,
  agent_id: string,
  agent_template_id: string,
  agent_name: string,
  ttlMs: number = SEVEN_DAYS_IN_MILLISECONDS,
): RecentTestChatsStorage => {
  if (!chat_id || !agent_id || !agent_template_id || !agent_name) return currentStorage;

  const now = Date.now();

  // Filter out expired chats from existing storage
  const validExistingChats = currentStorage.chats.filter((chat) => {
    const isExpired = now - chat.created_at > chat.ttl;
    return !isExpired;
  });

  // Create new chat entry
  const newChat: RecentTestChat = {
    chat_id,
    agent_id,
    agent_template_id,
    agent_name,
    created_at: now,
    ttl: ttlMs,
  };

  // Remove any existing chat with the same chat_id to avoid duplicates
  const filteredChats = validExistingChats.filter((chat) => chat.chat_id !== chat_id);

  // Add new chat to the beginning and limit to MAX_RECENT_CHATS
  const updatedChats = [newChat, ...filteredChats].slice(0, MAX_RECENT_CHATS);

  return {
    chats: updatedChats,
    stored_at: now,
  };
};

/**
 * Filters out expired chats from the storage
 */
export const filterExpiredChats = (storage: RecentTestChatsStorage): RecentTestChatsStorage => {
  const now = Date.now();

  const validChats = storage.chats.filter((chat) => {
    const isExpired = now - chat.created_at > chat.ttl;
    return !isExpired;
  });

  return {
    chats: validChats,
    stored_at: validChats.length !== storage.chats.length ? now : storage.stored_at,
  };
};

/**
 * Generates a tickets page URL with the chat_id filter
 * @param chat_id The chat ID to filter by
 * @returns URL string for the tickets page with chat_id filter
 */
export const generateTicketUrlForChat = (chat_id: string): string => {
  const params = new URLSearchParams();
  params.set('tab', 'tickets');
  params.set('medium', 'chat');
  params.set('conversation_id', chat_id);

  return `/tickets?${params.toString()}`;
};

/**
 * Hook to store a recent test chat
 * @returns A function to store a recent test chat
 */
export const useStoreRecentTestChat = () => {
  const setRecentChatsStorage = useSetAtom(recentTestChatsAtom);

  return useCallback(
    (
      chat_id: string,
      agent_id: string,
      agent_template_id: string,
      agent_name: string,
      ttlMs: number = SEVEN_DAYS_IN_MILLISECONDS,
    ) => {
      setRecentChatsStorage((currentStorage) => {
        return createStoreRecentTestChat(
          currentStorage,
          chat_id,
          agent_id,
          agent_template_id,
          agent_name,
          ttlMs,
        );
      });
    },
    [setRecentChatsStorage],
  );
};
