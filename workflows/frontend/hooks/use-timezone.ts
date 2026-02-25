import { DEFAULT_TIMEZONE } from '@/utils/constants';

/**
 * Simple hook that provides user's timezone
 * Uses browser's timezone as default
 */
export const useTimezone = () => {
  let timezone: string;
  try {
    timezone = Intl.DateTimeFormat().resolvedOptions().timeZone;
  } catch (error) {
    console.error('Error detecting timezone:', error);
    timezone = DEFAULT_TIMEZONE;
  }

  return timezone;
};
