interface ChartMetric {
  current: number | string;
  previous: number | string;
  change: number;
  trend: string;
  label: string;
  isPercentage?: boolean;
  type: string;
  isInverted?: boolean;
}

interface FormattedMetric {
  value: number | string;
  previousValue: number | string;
  change: number;
  direction: 'increase' | 'decrease' | 'constant';
  label: string;
  isPercentage?: boolean;
  type?: 'chip';
  isInverted?: boolean;
}

export const formatChartMetrics = (metrics: ChartMetric[] | undefined): FormattedMetric[] => {
  if (!metrics) return [];

  const getDirection = (trend: string): 'increase' | 'decrease' | 'constant' => {
    if (trend === 'up') return 'increase';
    if (trend === 'down') return 'decrease';
    return 'constant';
  };

  return metrics.map((stat) => ({
    value: stat.current,
    previousValue: stat.previous,
    change: stat.change,
    direction: getDirection(stat.trend),
    label: stat.label,
    isPercentage: stat.isPercentage,
    type: stat.type as 'chip',
    isInverted: stat.isInverted,
  }));
};
