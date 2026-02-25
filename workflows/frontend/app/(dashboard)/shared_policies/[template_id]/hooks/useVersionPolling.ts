import { useState, useRef, useEffect, useCallback } from 'react';
import type { SharedPolicyVersion } from '../../types';
import { SHARED_POLICY_POLLING, SHARED_POLICY_MESSAGES } from '../../constants';
import { toast } from 'sonner';

interface UseVersionPollingParams {
  refetchVersions: () => Promise<{ data: unknown }>;
}

export const useVersionPolling = ({ refetchVersions }: UseVersionPollingParams) => {
  const [isComputingVersion, setIsComputingVersion] = useState<string | null>(null);
  const mountedRef = useRef<boolean>(true);
  const timeoutIdsRef = useRef<Set<NodeJS.Timeout>>(new Set());

  useEffect(() => {
    mountedRef.current = true;
    return () => {
      mountedRef.current = false;
      // Clean up any pending timeouts
      timeoutIdsRef.current.forEach((id) => clearTimeout(id));
      timeoutIdsRef.current.clear();
    };
  }, []);

  const pollVersionComputed = useCallback(
    async (versionId: string) => {
      if (!mountedRef.current) return;
      setIsComputingVersion(versionId);

      for (let i = 0; i < SHARED_POLICY_POLLING.MAX_ATTEMPTS && mountedRef.current; i++) {
        // Create timeout and track it for cleanup
        const timeoutPromise = new Promise<void>((resolve) => {
          const timeoutId = setTimeout(() => {
            timeoutIdsRef.current.delete(timeoutId);
            resolve();
          }, SHARED_POLICY_POLLING.INTERVAL_MS);
          timeoutIdsRef.current.add(timeoutId);
        });

        await timeoutPromise;
        if (!mountedRef.current) break;

        try {
          const { data: freshVersions } = await refetchVersions();
          if (!mountedRef.current) break;

          const version = ((freshVersions || []) as SharedPolicyVersion[]).find(
            (v) => v.id === versionId,
          );
          if (version?.computed && Object.keys(version.computed).length > 0) {
            if (mountedRef.current) {
              setIsComputingVersion(null);
            }
            return;
          }
        } catch (error) {
          // Log but continue polling - temporary network issues shouldn't stop polling
          console.warn(`Polling attempt ${i + 1} failed:`, error);
        }
      }

      // Timeout reached
      if (mountedRef.current) {
        toast.warning(SHARED_POLICY_MESSAGES.COMPUTE_TIMEOUT);
        setIsComputingVersion(null);
      }
    },
    [refetchVersions],
  );

  return {
    isComputingVersion,
    pollVersionComputed,
  };
};
