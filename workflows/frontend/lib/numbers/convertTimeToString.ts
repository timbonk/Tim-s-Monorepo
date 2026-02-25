/**
 * Formats a time value in seconds to a human-readable string
 *
 * @param seconds - The time in seconds to format
 * @param options - Configuration options
 * @returns A formatted time string
 *
 * @example
 * // Returns "2 min 30 sec"
 * formatTime(150);
 *
 * @example
 * // Returns "2.5 min"
 * formatTime(150, { format: 'compact' });
 *
 * @example
 * // Returns "2 minutes 30 seconds"
 * formatTime(150, { longNames: true });
 *
 * @example
 * // Returns "1 d 20 hr" (showing only 2 units)
 * formatTime(150000, { maxUnits: 2 });
 */
export const convertTimeToString = (
  seconds: number,
  options: {
    format?: 'full' | 'compact' | 'decimal';
    longNames?: boolean;
    precision?: number;
    showSeconds?: boolean;
    showExactSmallValues?: boolean;
    maxUnits?: number;
    useDecimal?: boolean;
  } = {},
): string => {
  const {
    format = 'full',
    longNames = false,
    precision = 1,
    showSeconds = true,
    showExactSmallValues = false,
    maxUnits,
    useDecimal = false,
  } = options;

  if (isNaN(seconds) || seconds < 0) {
    return 'Invalid time';
  }

  // For very small values
  if (seconds < 1 && format !== 'decimal') {
    return '0 sec';
  }

  // For decimal format (e.g., "2.5 min")
  if (format === 'decimal' || useDecimal) {
    if (seconds >= 86400) {
      // 24 hours
      return `${(seconds / 86400).toFixed(precision)} ${longNames ? 'days' : 'd'}`;
    }
    if (seconds >= 3600) {
      // 1 hour
      return `${(seconds / 3600).toFixed(precision)} ${longNames ? 'hours' : 'hr'}`;
    }
    if (seconds >= 60) {
      // 1 minute
      return `${(seconds / 60).toFixed(precision)} ${longNames ? 'minutes' : 'min'}`;
    }
    return `${Math.floor(seconds)} ${longNames ? 'seconds' : 'sec'}`;
  }

  const minutes = Math.floor(seconds / 60);
  const remainingSeconds = Math.floor(seconds % 60);
  const hours = Math.floor(minutes / 60);
  const remainingMinutes = minutes % 60;
  const days = Math.floor(hours / 24);
  const remainingHours = hours % 24;

  // For compact format (highest unit only)
  if (format === 'compact') {
    if (days > 0) {
      return `${days} ${longNames ? (days === 1 ? 'day' : 'days') : 'd'}`;
    }
    if (hours > 0) {
      return `${hours} ${longNames ? (hours === 1 ? 'hour' : 'hours') : 'hr'}`;
    }
    if (minutes > 0) {
      return `${minutes} ${longNames ? (minutes === 1 ? 'minute' : 'minutes') : 'min'}`;
    }
    return `${remainingSeconds} ${longNames ? (remainingSeconds === 1 ? 'second' : 'seconds') : 'sec'}`;
  }

  // For full format (all relevant units)
  const parts: string[] = [];

  if (days > 0) {
    parts.push(`${days} ${longNames ? (days === 1 ? 'day' : 'days') : 'd'}`);
  }

  if (remainingHours > 0) {
    parts.push(`${remainingHours} ${longNames ? (remainingHours === 1 ? 'hour' : 'hours') : 'hr'}`);
  }

  if (remainingMinutes > 0) {
    parts.push(
      `${remainingMinutes} ${longNames ? (remainingMinutes === 1 ? 'minute' : 'minutes') : 'min'}`,
    );
  }

  if (showSeconds && remainingSeconds > 0) {
    parts.push(
      `${remainingSeconds} ${longNames ? (remainingSeconds === 1 ? 'second' : 'seconds') : 'sec'}`,
    );
  }

  // If maxUnits is specified, only return that many units
  if (maxUnits !== undefined && parts.length > maxUnits) {
    return parts.slice(0, maxUnits).join(' ');
  }

  return parts.join(' ');
};
