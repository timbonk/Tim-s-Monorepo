import { AggregationItem } from './types';

interface TimeSeriesMetrics {
  currentValue: number;
  previousValue: number;
  previousPreviousValue: number;
  currentChange: number;
  previousChange: number;
  currentDirection: 'increase' | 'decrease' | 'constant';
  previousDirection: 'increase' | 'decrease' | 'constant';
  divisor?: number;
}

export const getTimeSeriesValues = (
  data: AggregationItem[] | undefined,
  options: { divisor?: number } = {},
): TimeSeriesMetrics => {
  const { divisor = 1 } = options;

  const currentValue = (data?.[data?.length - 1]?.value || 0) / divisor;
  const previousValue = (data?.[data?.length - 2]?.value || 0) / divisor;
  const previousPreviousValue = (data?.[data?.length - 3]?.value || 0) / divisor;

  const currentChange = previousValue ? ((currentValue - previousValue) / previousValue) * 100 : 0;
  const previousChange = previousPreviousValue
    ? ((previousValue - previousPreviousValue) / previousPreviousValue) * 100
    : 0;

  const getDirection = (change: number) =>
    change > 0 ? 'increase' : change < 0 ? 'decrease' : 'constant';

  return {
    currentValue,
    previousValue,
    previousPreviousValue,
    currentChange,
    previousChange,
    currentDirection: getDirection(currentChange),
    previousDirection: getDirection(previousChange),
    divisor,
  };
};
