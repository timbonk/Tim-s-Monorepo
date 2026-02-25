import { useEffect } from 'react';

import { FROZEN_EMPTY_ARRAY } from '../constants';
import { usePersistentCallback } from './usePersistentCallback';

export const useOnMount = (callback: () => void) => {
  useEffect(() => {
    callback();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, FROZEN_EMPTY_ARRAY<unknown>());
};

export const useOnUnmount = (callback: () => void) => {
  const persistentCallback = usePersistentCallback(callback);
  useEffect(() => {
    return persistentCallback;
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, FROZEN_EMPTY_ARRAY<unknown>());
};
