export const formatDate = (value: any, isInSentence?: boolean) => {
  if (value === 0 || !value) return '-';

  const date = new Date(value);

  // Check if the date is today
  const today = new Date();
  const isToday = date.toDateString() === today.toDateString();

  // Check if the date is yesterday
  const yesterday = new Date();
  yesterday.setDate(yesterday.getDate() - 1);
  const isYesterday = date.toDateString() === yesterday.toDateString();

  // Check if the date is within the current year
  const isCurrentYear = date.getFullYear() === today.getFullYear();

  // Function to get ordinal suffix for day (1st, 2nd, 3rd, 4th, etc.)
  const getOrdinalSuffix = (day: number) => {
    if (day > 3 && day < 21) return 'th';
    switch (day % 10) {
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

  // Get day with ordinal suffix
  const dayWithSuffix = `${date.getDate()}${getOrdinalSuffix(date.getDate())}`;

  if (isToday) {
    // Format: "Today, 2:30 PM"
    return `${isInSentence ? 't' : 'T'}oday, ${date.toLocaleTimeString('en-US', { hour: 'numeric', minute: '2-digit', hour12: true })}`;
  } else if (isYesterday) {
    // Format: "Yesterday, 2:30 PM"
    return `${isInSentence ? 'y' : 'Y'}esterday, ${date.toLocaleTimeString('en-US', { hour: 'numeric', minute: '2-digit', hour12: true })}`;
  } else if (isCurrentYear) {
    // Format: "Jan 15th, 2:30 PM"
    const month = date.toLocaleString('en-US', { month: 'long' });
    const time = date.toLocaleString('en-US', {
      hour: 'numeric',
      minute: '2-digit',
      hour12: true,
    });
    return `${month} ${dayWithSuffix}, ${time}`;
  } else {
    // Format: "Jan 15th, 2022, 2:30 PM"
    const month = date.toLocaleString('en-US', { month: 'short' });
    const year = date.getFullYear();
    const time = date.toLocaleString('en-US', {
      hour: 'numeric',
      minute: '2-digit',
      hour12: true,
    });
    return `${month} ${dayWithSuffix}, ${year}, ${time}`;
  }
};
