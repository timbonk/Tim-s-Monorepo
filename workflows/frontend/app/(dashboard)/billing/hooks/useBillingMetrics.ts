import { useState, useCallback, useEffect, useRef } from 'react';
import { useAtomValue } from 'jotai';
import { activeOrgTokenAtom } from '@/jotai/auth';
import { fetchBillingMetrics } from '@/api/billing';
import { BillingCycle, BillingMetricsResponse } from '@/types/billing';
import { toast } from 'sonner';

export const useBillingMetrics = () => {
  const accessToken = useAtomValue(activeOrgTokenAtom);
  const [isLoading, setIsLoading] = useState(false);
  const [metrics, setMetrics] = useState<BillingMetricsResponse | null>(null);
  const [error, setError] = useState<string | null>(null);
  const isMountedRef = useRef(true);

  useEffect(() => {
    // Ensure ref is correct across remounts / fast refresh
    isMountedRef.current = true;
    return () => {
      isMountedRef.current = false;
    };
  }, []);

  const loadMetrics = useCallback(
    async (billingCycle: BillingCycle, teamId?: string) => {
      if (!accessToken) {
        toast.error('Authentication required');
        return;
      }

      if (isMountedRef.current) {
        setIsLoading(true);
        setError(null);
      }
      try {
        const response = await fetchBillingMetrics(
          { billing_cycle: billingCycle, team_id: teamId },
          accessToken,
        );
        if (isMountedRef.current) {
          setMetrics(response);
        }
      } catch (error) {
        toast.error('Failed to load billing metrics');
        console.error(error);
        if (isMountedRef.current) {
          setError('Failed to load billing metrics');
        }
      } finally {
        if (isMountedRef.current) {
          setIsLoading(false);
        }
      }
    },
    [accessToken],
  );

  return {
    metrics,
    isLoading,
    error,
    loadMetrics,
  };
};
