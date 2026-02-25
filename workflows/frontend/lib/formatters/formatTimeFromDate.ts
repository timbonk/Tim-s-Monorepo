export const formatTimeFromDate = (date: Date): string => {
  // Get current time
  const now = new Date().getTime();

  // Get timestamp from provided date
  const timestamp = date.getTime();

  // Calculate difference in seconds
  const diffMs = timestamp - now;
  const diffSeconds = Math.floor(diffMs / 1000);

  // Check if date is in the future
  if (diffSeconds >= 0) {
    // Less than a minute
    if (diffSeconds < 60) {
      return 'less than a minute';
    }
    // Minutes
    else if (diffSeconds < 3600) {
      const minutes = Math.floor(diffSeconds / 60);
      return `${minutes} minute${minutes !== 1 ? 's' : ''}`;
    }
    // Hours with minutes
    else if (diffSeconds < 86400) {
      const hours = Math.floor(diffSeconds / 3600);
      const remainingMinutes = Math.floor((diffSeconds % 3600) / 60);

      if (remainingMinutes === 0) {
        return `${hours} hour${hours !== 1 ? 's' : ''}`;
      }
      return `${hours} hour${hours !== 1 ? 's' : ''} ${remainingMinutes} minute${remainingMinutes !== 1 ? 's' : ''}`;
    }
    // Days
    else {
      const days = Math.floor(diffSeconds / 86400);
      const remainingHours = Math.floor((diffSeconds % 86400) / 3600);

      if (remainingHours === 0) {
        return `${days} day${days !== 1 ? 's' : ''}`;
      }
      return `${days} day${days !== 1 ? 's' : ''} ${remainingHours} hour${remainingHours !== 1 ? 's' : ''}`;
    }
  } else {
    return 'now';
  }
};
