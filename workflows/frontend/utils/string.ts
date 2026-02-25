/**
 * String utility functions for the frontend application
 */

interface GetUserInitialsArgsIface {
  userName?: string;
  userEmail?: string;
  userId?: string;
}

/**
 * Get user initials with smart fallbacks
 *
 * Priority order:
 * 1. User name (first + last initial, or first initial if only one name)
 * 2. Email (first character of username part)
 * 3. User ID (first character)
 * 4. Default fallback ('?')
 */
export const getUserInitials = (args: GetUserInitialsArgsIface): string => {
  const { userName, userEmail, userId } = args;
  // Try to get initials from user name first
  if (userName && userName.trim()) {
    const nameParts = userName
      .trim()
      .split(' ')
      .filter((part) => part.length > 0);
    if (nameParts.length >= 2) {
      // First and last initial
      return (nameParts[0].charAt(0) + nameParts[nameParts.length - 1].charAt(0)).toUpperCase();
    } else if (nameParts.length === 1) {
      // Just first initial if only one name
      return nameParts[0].charAt(0).toUpperCase();
    }
  }

  // Fallback to email if name not available
  if (userEmail && userEmail.trim()) {
    return userEmail.charAt(0).toUpperCase();
  }

  // Final fallback to user ID
  if (userId && userId.trim()) {
    return userId.charAt(0).toUpperCase();
  }

  // Default fallback
  return '?';
};
