export const formatTimeFromNow = (
  epoch: string | number,
): { text: string; status: 'red' | 'yellow' | 'white' } => {
  // Convert epoch to number if it's a string
  const epochMs = typeof epoch === 'string' ? parseInt(epoch, 10) : epoch;

  // Calculate difference in seconds
  const now = Date.now();
  const diffMs = now - epochMs;
  const diffSeconds = Math.floor(diffMs / 1000);

  // Initialize result
  let text = '';
  let status: 'red' | 'yellow' | 'white' = 'white';

  // Less than a minute
  if (diffSeconds < 60) {
    text = 'just now';
    status = 'red';
  }
  // Minutes
  else {
    const minutes = Math.floor(diffSeconds / 60);
    if (minutes < 60) {
      text = `${minutes} minute${minutes !== 1 ? 's' : ''} ago`;
      status = 'red';
    }
    // Hours
    else {
      const hours = Math.floor(diffSeconds / (60 * 60));
      if (hours < 24) {
        text = `${hours} hour${hours !== 1 ? 's' : ''} ago`;
        status = 'red';
      }
      // Days
      else {
        const days = Math.floor(diffSeconds / (60 * 60 * 24));
        if (days < 7) {
          text = `${days} day${days !== 1 ? 's' : ''} ago`;
          status = days === 1 ? 'red' : 'yellow';
        }
        // Weeks
        else {
          const weeks = Math.floor(diffSeconds / (60 * 60 * 24 * 7));
          if (weeks < 4) {
            text = `${weeks} week${weeks !== 1 ? 's' : ''} ago`;
            status = weeks === 1 ? 'yellow' : 'white';
          }
          // More than a month
          else {
            text = 'over a month ago';
            status = 'white';
          }
        }
      }
    }
  }

  return { text, status };
};
