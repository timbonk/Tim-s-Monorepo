import { TrendMetric } from '@/components/metrics/types';
import { ChartMetric, MetricChartDataUnit } from '@/app/utils/charts';

/**
 * Converts a ChartMetric object to a TrendMetric object.
 *
 * @param data - The dashboard metric data to convert.
 * @returns A TrendMetric object with calculated trend information.
 */
const trendToDirectionMap = {
  up: 'increase',
  down: 'decrease',
  neutral: 'constant',
} as const;
export const convertDashboardToTrendMetric = (data: ChartMetric): TrendMetric => {
  const currentValueNum = Number(data.value);
  const previousValueNum =
    data.previous_value !== undefined ? Number(data.previous_value) : undefined;

  // Use the provided change value if available, otherwise calculate it
  let change = 0;
  if (data.change !== undefined && data.change !== null) {
    // If change is provided as a string, convert it to number
    change = typeof data.change === 'string' ? Number(data.change) : data.change;
  } else if (previousValueNum !== undefined && previousValueNum !== 0) {
    // Fallback calculation if change is not provided
    change = ((currentValueNum - previousValueNum) / previousValueNum) * 100;
  } else if (previousValueNum === 0 && currentValueNum !== 0) {
    change = 100;
  }

  const direction =
    data.trend && trendToDirectionMap[data.trend as keyof typeof trendToDirectionMap];

  const trendMetric: TrendMetric = {
    label: data.label,
    value: data.value,
    previousValue: data.previous_value !== undefined ? data.previous_value : 0,
    direction: direction || 'constant',
    isPercentage: data.unit === MetricChartDataUnit.PERCENTAGE,
    change: change,
    type: 'chip',
    unit: data?.unit as TrendMetric['unit'],
  };

  return trendMetric;
};
