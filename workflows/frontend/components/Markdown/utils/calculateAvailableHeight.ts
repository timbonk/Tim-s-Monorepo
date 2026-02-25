// Function to calculate available screen height minus fixed elements
export const calculateAvailableHeight = (headerHeight: number) => {
  if (typeof window === 'undefined') return 400; // Default for SSR
  return window.innerHeight - headerHeight;
};
