import { useRef } from 'react';

/**
 * Returns a ref object whose `.current` value is always synced to the latest input.
 *
 * Useful inside async callbacks, timers, or subscriptions where you need fresh values
 * without causing re-renders.
 *
 * @param value - Value to keep in the ref.
 * @returns Stable React ref with up-to-date `.current`.
 *
 * @example
 * const latestFilters = useLatestRef(filters);
 *
 * const runSearch = usePersistentCallback(() => {
 *   search(latestFilters.current);
 * });
 */
export const useLatestRef = <T>(value: T) => {
  const ref = useRef(value);
  ref.current = value;
  return ref;
};
