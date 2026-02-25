// Helper to determine gradient class based on time of day
export const getTimeOfDayGradient = () => {
  const hour = new Date().getHours();
  if (hour >= 5 && hour < 12) {
    // Morning: orange to yellow
    return 'linear-gradient(to bottom, rgba(249, 115, 22, 0.1), transparent)'; // orange
  } else if (hour >= 12 && hour < 17) {
    // Afternoon: blue to teal
    return 'linear-gradient(to bottom, rgba(37, 99, 235, 0.1), transparent)'; // blue
  } else {
    // Evening: indigo to purple
    return 'linear-gradient(to bottom, rgba(79, 70, 229, 0.1), transparent)'; // purple
  }
};
