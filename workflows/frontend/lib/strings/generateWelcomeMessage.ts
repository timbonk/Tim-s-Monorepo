export const generateWelcomeMessage = (firstName?: string | null): string => {
  const name = firstName ? `, ${firstName}` : '';
  const hour = new Date().getHours();

  if (hour >= 5 && hour < 12) {
    return `Good morning${name}`;
  } else if (hour >= 12 && hour < 17) {
    return `Good afternoon${name}`;
  } else {
    return `Good evening${name}`;
  }
};
