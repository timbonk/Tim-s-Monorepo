export interface TrendMetric {
  value: number | string;
  previousValue: number | string;
  change: number;
  direction: 'increase' | 'decrease' | 'constant';
  label: string;
  isPercentage?: boolean;
  type?: 'chip';
  isInverted?: boolean;
  unit?: 'percentage' | 'count' | 'duration';
}
