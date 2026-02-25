/**
 * Format a date in the format "Mon, Dec 27, 12:00 AM"
 */
export const formatDate = (milliseconds: number): string => {
  const date = new Date(milliseconds);

  // TODO: @darrel - Implement robust date formatting
  return date.toLocaleString('en-US', {
    weekday: 'short',
    month: 'short',
    day: 'numeric',
    hour: 'numeric',
    minute: '2-digit',
    hour12: true,
  });
};
