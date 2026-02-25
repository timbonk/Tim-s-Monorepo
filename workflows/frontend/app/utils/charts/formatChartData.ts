import { formatTableDate } from '@/app/(dashboard)/utils';
import { AggregationItem } from './types';

export const formatChartData = (
  data: AggregationItem[] | undefined,
  options: { divisor?: number } = {},
) => {
  const { divisor = 1 } = options;
  return (data || []).map((item) => ({
    name: formatTableDate(Number(item.name)),
    value: item.value / divisor,
  }));
};
