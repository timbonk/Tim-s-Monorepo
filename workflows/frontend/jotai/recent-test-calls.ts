import { atomWithStorage } from 'jotai/utils';
import { useSetAtom, useAtomValue } from 'jotai';
import { useCallback } from 'react';

const SEVEN_DAYS_IN_MILLISECONDS = 7 * 24 * 60 * 60 * 1000;

export interface RecentTestCall {
  call_id: string;
  agent_id: string;
  agent_template_id: string;
  agent_name: string;
  created_at: number;
  ttl: number;
}

interface RecentTestCallsStorage {
  calls: RecentTestCall[];
  stored_at: number;
}

const MAX_RECENT_CALLS = 10;

export const recentTestCallsAtom = atomWithStorage<RecentTestCallsStorage>('recent_test_calls', {
  calls: [],
  stored_at: Date.now(),
});

/**
 * Stores a test call in the recent calls list
 * @param call_id The room/call ID from the test call
 * @param agent_id The agent ID that was tested
 * @param agent_template_id The agent template ID that was tested
 * @param agent_name The display name of the agent
 * @param ttlMs Time to live in milliseconds, defaults to 7 days
 */
export const createStoreRecentTestCall = (
  currentStorage: RecentTestCallsStorage,
  call_id: string,
  agent_id: string,
  agent_template_id: string,
  agent_name: string,
  ttlMs: number = SEVEN_DAYS_IN_MILLISECONDS,
): RecentTestCallsStorage => {
  if (!call_id || !agent_id || !agent_template_id || !agent_name) return currentStorage;

  const now = Date.now();

  // Filter out expired calls from existing storage
  const validExistingCalls = currentStorage.calls.filter((call) => {
    const isExpired = now - call.created_at > call.ttl;
    return !isExpired;
  });

  // Create new call entry
  const newCall: RecentTestCall = {
    call_id,
    agent_id,
    agent_template_id,
    agent_name,
    created_at: now,
    ttl: ttlMs,
  };

  // Remove any existing call with the same call_id to avoid duplicates
  const filteredCalls = validExistingCalls.filter((call) => call.call_id !== call_id);

  // Add new call to the beginning and limit to MAX_RECENT_CALLS
  const updatedCalls = [newCall, ...filteredCalls].slice(0, MAX_RECENT_CALLS);

  return {
    calls: updatedCalls,
    stored_at: now,
  };
};

/**
 * Filters out expired calls from the storage
 */
export const filterExpiredCalls = (storage: RecentTestCallsStorage): RecentTestCallsStorage => {
  const now = Date.now();

  const validCalls = storage.calls.filter((call) => {
    const isExpired = now - call.created_at > call.ttl;
    return !isExpired;
  });

  return {
    calls: validCalls,
    stored_at: validCalls.length !== storage.calls.length ? now : storage.stored_at,
  };
};

/**
 * Generates a tickets page URL with the call_id filter
 * @param call_id The call ID to filter by
 * @returns URL string for the tickets page with call_id filter
 */
export const generateTicketUrlForCall = (call_id: string): string => {
  const params = new URLSearchParams();
  params.set('tab', 'tickets');
  params.set('medium', 'voice');
  params.set('call_id', call_id);

  return `/tickets?${params.toString()}`;
};

/**
 * Hook to store a recent test call
 * @returns A function to store a recent test call
 */
export const useStoreRecentTestCall = () => {
  const setRecentCallsStorage = useSetAtom(recentTestCallsAtom);

  return useCallback(
    (
      call_id: string,
      agent_id: string,
      agent_template_id: string,
      agent_name: string,
      ttlMs: number = SEVEN_DAYS_IN_MILLISECONDS,
    ) => {
      setRecentCallsStorage((currentStorage) => {
        return createStoreRecentTestCall(
          currentStorage,
          call_id,
          agent_id,
          agent_template_id,
          agent_name,
          ttlMs,
        );
      });
    },
    [setRecentCallsStorage],
  );
};
