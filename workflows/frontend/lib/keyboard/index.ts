// Keyboard and focus-related utilities

/**
 * Returns true if the keyboard event originated from a text-entry context
 * where we should not trigger global keyboard navigation (e.g. when typing).
 */
export const isUserTyping = (event: KeyboardEvent): boolean => {
  const target = event.target as HTMLElement | null;
  if (!target) return false;
  const tagName = target.tagName.toLowerCase();
  // Prevent keyboard navigation when user is typing in form fields or editable content
  return tagName === 'input' || tagName === 'textarea' || target.isContentEditable;
};
