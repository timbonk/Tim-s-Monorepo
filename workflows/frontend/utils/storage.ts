const TWENTY_FOUR_HOURS_IN_MILLISECONDS = 24 * 60 * 60 * 1000;
const SEVEN_DAYS_IN_MILLISECONDS = 7 * 24 * 60 * 60 * 1000;

// Storage key constants with proper namespacing
const STORAGE_KEYS = {
  AGENT_TEMPLATE_ID: (agentTemplateId: string) => `agent_template_id:${agentTemplateId}`,
  RECENT_TEST_CALLS: 'recent_test_calls',
} as const;

interface StorageItem {
  value: string;
  stored_at: number;
  ttl: number; // time to live in milliseconds
}

/**
 * Stores an agent's version ID in localStorage with TTL
 * @param ttlMs Time to live in milliseconds, defaults to 24 hours
 */
export const storeRecentlyViewedAgent = (
  agentTemplateId: string,
  agentId: string | undefined,
  ttlMs: number = TWENTY_FOUR_HOURS_IN_MILLISECONDS,
) => {
  clearExpiredRecentlyViewedAgent(agentTemplateId);
  if (!agentId) return;

  const item: StorageItem = {
    value: agentId,
    stored_at: Date.now(),
    ttl: ttlMs,
  };

  localStorage.setItem(STORAGE_KEYS.AGENT_TEMPLATE_ID(agentTemplateId), JSON.stringify(item));
};

/**
 * Retrieves an agent's version ID from localStorage
 * Handles TTL expiration check
 * @returns The stored version ID or undefined if not found or expired
 */
export const getStoredRecentlyViewedAgent = (agentTemplateId: string): string | undefined => {
  clearExpiredRecentlyViewedAgent(agentTemplateId);

  if (!agentTemplateId) return undefined;

  const storedItem = localStorage.getItem(STORAGE_KEYS.AGENT_TEMPLATE_ID(agentTemplateId));
  if (!storedItem) return undefined;

  try {
    const item: StorageItem = JSON.parse(storedItem);
    const now = Date.now();
    const isExpired = now - item.stored_at > item.ttl;

    if (isExpired) {
      // Clean up expired item
      localStorage.removeItem(STORAGE_KEYS.AGENT_TEMPLATE_ID(agentTemplateId));
      return undefined;
    }

    return item.value;
  } catch (error) {
    // Handle case where stored item isn't in the expected format
    // (e.g., from previous version of the code)
    localStorage.removeItem(STORAGE_KEYS.AGENT_TEMPLATE_ID(agentTemplateId));
    return undefined;
  }
};

/**
 * Clears an expired agent version from localStorage
 * @returns true if item was cleared, false if item doesn't exist or isn't expired
 */
export const clearExpiredRecentlyViewedAgent = (agentTemplateId: string): boolean => {
  if (!agentTemplateId) return false;

  const storedItem = localStorage.getItem(STORAGE_KEYS.AGENT_TEMPLATE_ID(agentTemplateId));
  if (!storedItem) return false;

  try {
    const item: StorageItem = JSON.parse(storedItem);
    const now = Date.now();
    const isExpired = now - item.stored_at > item.ttl;

    if (isExpired) {
      localStorage.removeItem(STORAGE_KEYS.AGENT_TEMPLATE_ID(agentTemplateId));
      return true;
    }

    return false;
  } catch (error) {
    // Clean up invalid items
    localStorage.removeItem(STORAGE_KEYS.AGENT_TEMPLATE_ID(agentTemplateId));
    return true;
  }
};
