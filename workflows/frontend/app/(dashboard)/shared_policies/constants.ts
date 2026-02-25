// Polling configuration for version computation
export const SHARED_POLICY_POLLING = {
  MAX_ATTEMPTS: 30,
  INTERVAL_MS: 1000,
} as const;

// User-facing messages
export const SHARED_POLICY_MESSAGES = {
  SAVE_SUCCESS: 'Draft saved',
  PUBLISH_SUCCESS: 'Version published',
  DELETE_CONFIRM:
    'Are you sure you want to delete this shared policy? This action cannot be undone.',
  ATTACH_SUCCESS: 'Agent attached successfully',
  DETACH_SUCCESS: 'Agent detached successfully',
  UPDATE_AGENTS_SUCCESS: 'Agents updated to latest version',
  COMPUTE_TIMEOUT:
    'Version computation is taking longer than expected. Please refresh to check status.',
} as const;

// Editor view types
export const EDITOR_VIEW = {
  DRAFT: 'draft',
} as const;
