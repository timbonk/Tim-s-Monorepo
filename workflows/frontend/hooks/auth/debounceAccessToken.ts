import { useState, useEffect, useRef } from 'react';

/**
 * A custom hook that debounces access token changes to prevent
 * excessive re-renders when the token refreshes multiple times
 * in quick succession.
 *
 * @param accessToken The current access token
 * @param delay The debounce delay in milliseconds (default: 300ms)
 * @returns The debounced access token
 */
export const useDebounceAccessToken = (accessToken: string | null, delay = 300): string | null => {
  const [debouncedToken, setDebouncedToken] = useState(accessToken);
  const timerRef = useRef<NodeJS.Timeout | null>(null);

  useEffect(() => {
    // Clear any existing timer
    if (timerRef.current) {
      clearTimeout(timerRef.current);
    }

    // Set a new timer to update the debounced token after the specified delay
    timerRef.current = setTimeout(() => {
      setDebouncedToken(accessToken);
    }, delay);

    // Cleanup on unmount or when dependencies change
    return () => {
      if (timerRef.current) {
        clearTimeout(timerRef.current);
      }
    };
  }, [accessToken, delay]);

  return debouncedToken;
};
