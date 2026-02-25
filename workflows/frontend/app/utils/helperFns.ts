import { ChatMessage } from '../(dashboard)/dashboard/types';

/**
 * Converts a timestamp in milliseconds to a formatted string in "MMM D, HH:mm" format.
 * @param timestamp - Timestamp in milliseconds.
 * @returns Formatted string in "MMM D, HH:mm" 24-hour time format.
 */
export const formatTimestampShort = (timestamp: number): string => {
  const date = new Date(timestamp);

  // Format date parts
  const monthNames = [
    'Jan',
    'Feb',
    'Mar',
    'Apr',
    'May',
    'Jun',
    'Jul',
    'Aug',
    'Sep',
    'Oct',
    'Nov',
    'Dec',
  ];
  const month = monthNames[date.getMonth()];
  const day = date.getDate();
  const hours = String(date.getHours()).padStart(2, '0');
  const minutes = String(date.getMinutes()).padStart(2, '0');

  return `${month} ${day}, ${hours}:${minutes}`;
};

/**
 * Converts a timestamp in milliseconds to a long formatted date string with ordinal suffix.
 * @param timestamp - Timestamp in milliseconds
 * @returns Formatted string (e.g. "3rd Nov 2023, 13:33:12")
 */
export const formatTimestampLong = (timestamp: number): string => {
  const date = new Date(timestamp);

  const monthNames = [
    'Jan',
    'Feb',
    'Mar',
    'Apr',
    'May',
    'Jun',
    'Jul',
    'Aug',
    'Sep',
    'Oct',
    'Nov',
    'Dec',
  ];
  const month = monthNames[date.getMonth()];
  const day = date.getDate();
  const hours = String(date.getHours()).padStart(2, '0');
  const minutes = String(date.getMinutes()).padStart(2, '0');
  const seconds = String(date.getSeconds()).padStart(2, '0');
  const ordinalSuffix = getOrdinalSuffix(day);

  return `${day}${ordinalSuffix} ${month} ${date.getFullYear()}, ${hours}:${minutes}:${seconds}`;
};

/**
 * Returns the ordinal suffix (st, nd, rd, th) for a number
 * @param n - Number to get suffix for
 * @returns Ordinal suffix string
 */
const getOrdinalSuffix = (n: number): string => {
  if (n > 3 && n < 21) return 'th';
  switch (n % 10) {
    case 1:
      return 'st';
    case 2:
      return 'nd';
    case 3:
      return 'rd';
    default:
      return 'th';
  }
};

/**
 * Extracts the first user message from a conversation history.
 * @param conversation - Array of chat messages.
 * @returns First user message or 'N/A' if no user message is found.
 */
export const firstUserMessage = (conversation: ChatMessage[]): string => {
  const firstUserMsg = conversation?.find((msg) => msg.role === 'user');
  const content = firstUserMsg
    ? Array.isArray(firstUserMsg?.content)
      ? 'Image Attached'
      : firstUserMsg?.content
    : 'N/A';
  return content.length > 25 ? content.substring(0, 25) + '...' : content;
};

/**
 * Formats a duration in seconds to a string showing days, hours, minutes, and seconds as needed.
 * Only includes units that have non-zero values.
 * @param seconds - Duration in seconds.
 * @returns Formatted duration string (e.g. "2d 5h", "1h 30min", "45sec")
 */
export const formatDuration = (seconds: number): string => {
  const days = Math.floor(seconds / (24 * 3600));
  const hours = Math.floor((seconds % (24 * 3600)) / 3600);
  const minutes = Math.floor((seconds % 3600) / 60);
  const remainingSeconds = Math.floor(seconds % 60);

  const parts: string[] = [];

  if (days > 0) parts.push(`${days}d`);
  if (hours > 0) parts.push(`${hours}h`);
  if (minutes > 0) parts.push(`${minutes}m`);
  if (remainingSeconds > 0 || parts.length === 0) parts.push(`${remainingSeconds}s`);

  return parts.join(' ');
};
