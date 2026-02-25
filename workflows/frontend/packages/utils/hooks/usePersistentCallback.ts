// eslint-disable-next-line no-restricted-imports -- usePersistentCallback is the implementation that wraps useCallback
import { useCallback, useRef } from 'react';

/**
 * Returns a function with a stable identity that always calls the latest `callback`.
 *
 * This is the default callback hook for this codebase and generally replaces
 * direct `useCallback` usage for simplicity and fewer unnecessary re-renders.
 *
 * Use this when consumers depend on callback reference stability (for example,
 * event subscriptions, effect cleanup, or memoized children), while still
 * allowing callback logic to read the newest props/state.
 *
 * Prefer `useCallback` only when callback identity is intentionally tied to a
 * dependency list as part of a specific behavior contract.
 *
 * @param callback - Callback implementation for the current render.
 * @returns A stable callback reference that forwards all arguments and return value.
 *
 * @example
 * const onResize = usePersistentCallback(() => {
 *   setWidth(window.innerWidth);
 * });
 *
 * useEffect(() => {
 *   window.addEventListener('resize', onResize);
 *   return () => window.removeEventListener('resize', onResize);
 * }, [onResize]); // onResize reference stays stable
 */
export const usePersistentCallback = <T extends unknown[], S extends unknown | void>(
  callback: (...args: T) => S = () => undefined as S,
) => {
  const callbackRef = useRef(callback);
  callbackRef.current = callback;

  const persistentCallback = useCallback((...args: T) => {
    return callbackRef.current(...args);
  }, []);

  return persistentCallback;
};
