import { AggregationItem, Metric } from './types';

export const calculateMetric = (
  data: AggregationItem[] | undefined,
  options: { divisor?: number; showPriorPeriod?: boolean } = {},
): Metric | undefined => {
  if (!data?.length) return undefined;

  const { divisor = 1, showPriorPeriod = false } = options;

  const lastValue = data[data.length - 1].value / divisor;
  const previousValue = (data[data.length - 2]?.value ?? data[data.length - 1].value) / divisor;
  const previousPreviousValue = showPriorPeriod
    ? (data[data.length - 3]?.value ?? previousValue) / divisor
    : undefined;

  const change = ((lastValue - previousValue) / previousValue) * 100;
  const previousChange = previousPreviousValue
    ? ((previousValue - previousPreviousValue) / previousPreviousValue) * 100
    : undefined;

  const getDirection = (val: number): 'increase' | 'decrease' | 'constant' =>
    val > 0 ? 'increase' : val < 0 ? 'decrease' : 'constant';

  return {
    label: 'Metric',
    current: lastValue,
    previous: previousValue,
    change: change,
    trend:
      getDirection(change) === 'increase'
        ? 'up'
        : getDirection(change) === 'decrease'
          ? 'down'
          : 'neutral',
  };
};
