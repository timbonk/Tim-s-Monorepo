import { useEffect, useRef } from 'react';

/**
 * `useEffect` variant that runs only on updates (not on initial mount).
 *
 * Use this for change-driven side effects where the first render should be ignored.
 * Behavior matches `useEffect` on subsequent renders, including cleanup handling.
 *
 * **React Strict Mode warning:** this hook does not work correctly under Strict Mode.
 * In development, React intentionally runs effects twice on mount (mount → cleanup → remount).
 * Because the `isFirstRender` ref survives the remount, it is already `false` on the second
 * mount cycle, causing the effect to fire on what appears to the user as the initial render —
 * exactly the behavior this hook is meant to suppress.
 *
 * @param effect - Effect callback executed after dependency updates; may return a cleanup function.
 * @param dependencies - Dependency list used to determine when to re-run `effect`.
 */
export const useOnChange: typeof useEffect = (effect, dependencies) => {
  const isFirstRender = useRef(true);
  useEffect(() => {
    if (isFirstRender.current) {
      isFirstRender.current = false;
      return;
    }
    return effect();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, dependencies);
};
