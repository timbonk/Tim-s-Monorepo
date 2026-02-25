/**
 * Sanitize an arbitrary string into a safe, cross-platform filename.
 * - Replaces forbidden characters (\\ / : * ? " < > |) with '-'
 * - Collapses whitespace and trims
 * - Removes leading/trailing dots and dashes
 * - Limits length to 255 chars
 * - Falls back to 'untitled' if empty post-sanitization
 */
export const sanitizeToFileName = (name: string): string => {
  return (
    (name || 'untitled')
      .replace(/[\\/:*?"<>|]/g, '-')
      .replace(/\s+/g, ' ')
      .trim()
      .replace(/^[.\-]+|[.\-]+$/g, '')
      .slice(0, 255) || 'untitled'
  );
};
