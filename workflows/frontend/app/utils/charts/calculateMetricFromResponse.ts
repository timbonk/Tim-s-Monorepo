import { AggregationResponse } from '@/app/utils/charts/types';

export const calculateMetricFromResponse = (
  response: AggregationResponse | undefined,
  divisor?: number,
) => {
  if (!response) return undefined;

  const change = response.change_percentage || 0;
  return {
    label: 'Average',
    current: response.current ? response.current / (divisor ? divisor : 1) : 0,
    previous: response.previous ? response.previous / (divisor ? divisor : 1) : 0,
    change,
    trend: change > 0 ? 'up' : change < 0 ? 'down' : 'neutral',
  };
};
