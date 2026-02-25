import { useEffect, useMemo, useRef, useState } from 'react';

import { useLatestRef } from './useLatestRef';
import { usePersistentCallback } from './usePersistentCallback';

/**
 * Returns `true` when dependency values differ from the previous render.
 *
 * Comparison is index-based strict equality (`!==`), similar to how dependency arrays
 * are conceptually checked in React hooks.
 *
 * @param dependencies - Ordered dependency list to compare.
 * @returns `true` if length changed or any dependency differs by index.
 *
 * @example
 * const didFiltersChange = useDepsChanged([query, status, sortBy]);
 * if (didFiltersChange) {
 *   resetPagination();
 * }
 */
const useDepsChanged = (dependencies: unknown[]) => {
  const dependenciesRef = useRef<unknown[]>(dependencies);

  const didChange =
    dependencies.length !== dependenciesRef.current.length ||
    dependencies.some((dependency, index) => dependency !== dependenciesRef.current[index]);

  dependenciesRef.current = dependencies;
  return didChange;
};

/**
 * State bound to an external value: allows local edits freely, but resets to
 * `initialState` whenever it changes.
 *
 * The optional `onChange` callback fires after local edits but is suppressed when
 * the state resets due to `initialState` changing — only user-driven changes are
 * reported, not external resets.
 *
 * @param initialState - External value this state is bound to.
 * @param onChange - Called after every local state change; skipped on external resets.
 * @returns Tuple of current value and setter.
 *
 * @example
 * const [draftName, setDraftName] = useBoundState(user.name);
 * // draftName can be edited locally; resets automatically when user.name changes.
 *
 * @example
 * // With onChange — fires on local edits only, not on external resets
 * const [pageNumber, setPageNumber] = useBoundState(currentPage, onPageChange);
 */
export const useBoundState = <T>(initialState: T, onChange?: (value: T) => void) => {
  const [state, setState] = useState(initialState);
  const currentState = useLatestRef(state);
  const skipChangeRef = useRef(true);

  if (useDepsChanged([initialState])) {
    currentState.current = initialState;
    setState(currentState.current);
    skipChangeRef.current = true;
  }

  const persistentOnChange = usePersistentCallback(onChange);
  useEffect(() => {
    if (skipChangeRef.current) {
      skipChangeRef.current = false;
    } else {
      persistentOnChange(state);
    }
  }, [persistentOnChange, state]);

  return [currentState.current, setState] as const;
};

/**
 * State derived from a factory function, recomputed whenever dependencies change.
 * Callers can override the value via the setter; the override is discarded on the
 * next dependency change.
 *
 * Delegates to `useBoundState` — the `onChange` callback follows the same contract:
 * fires on local edits, suppressed when deps change and the value is recomputed.
 *
 * @param initialState - Factory that computes the initial/reset value, like `useMemo`.
 * @param dependencies - Values the factory closes over; trigger a recompute when changed.
 * @param onChange - Called after every local state change; skipped on recomputes.
 * @returns Tuple of current computed value and setter.
 *
 * @example
 * const [selected, setSelected] = useComputedState(
 *   () => items.find((item) => item.id === selectedId) ?? null,
 *   [items, selectedId],
 * );
 */
export const useComputedState = <T, S extends unknown[]>(
  initialState: () => T,
  dependencies: S,
  onChange?: (value: T) => void,
) => {
  // eslint-disable-next-line react-hooks/exhaustive-deps
  const initialValue = useMemo(() => initialState(), dependencies);
  return useBoundState(initialValue, onChange);
};
