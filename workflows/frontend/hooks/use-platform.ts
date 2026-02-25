import { useMemo } from 'react';

export interface PlatformInfo {
  isMac: boolean;
  isWindows: boolean;
  isLinux: boolean;
}

/**
 * Hook to detect the user's platform/operating system
 * Useful for showing platform-specific keyboard shortcuts and behaviors
 */
export const usePlatform = (): PlatformInfo => {
  return useMemo(() => {
    if (typeof navigator === 'undefined') {
      return {
        isMac: false,
        isWindows: false,
        isLinux: false,
      };
    }

    const userAgent = navigator.userAgent.toUpperCase();
    const isMac = userAgent.includes('MAC');
    const isWindows = userAgent.includes('WIN');
    const isLinux = userAgent.includes('LINUX') && !userAgent.includes('ANDROID');

    return {
      isMac,
      isWindows,
      isLinux,
    };
  }, []);
};

/**
 * Simplified hook that only returns whether the user is on Mac
 * For cases where you only need to know Mac vs non-Mac
 */
export const useIsMac = (): boolean => {
  const { isMac } = usePlatform();
  return isMac;
};
