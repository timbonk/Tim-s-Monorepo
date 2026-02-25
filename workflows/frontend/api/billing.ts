import { post } from '@/api/base';
import { BillingMetricsRequest, BillingMetricsResponse } from '@/types/billing';

export const fetchBillingMetrics = (
  request: BillingMetricsRequest,
  accessToken: string,
): Promise<BillingMetricsResponse> => {
  return post<BillingMetricsResponse>('/analytics/billing/get_metrics', request, {}, accessToken);
};
