import { ArrowUpRight, ArrowDownRight, ArrowRight } from 'lucide-react';
import { formatPercentage } from '@/app/utils/numbers/formatPercentage';
import { ValueChangeDirection } from '@/app/(dashboard)/dashboard/components/charts/DashboardMetric';
import { BodySmall } from '../typography/brand';

export interface TrendMetricProps {
  value: number;
  trend: ValueChangeDirection;
  className?: string;
  size?: 'small' | 'default';
  type?: 'chip';
  label?: string;
  isInverted?: boolean;
  useNeutral?: boolean;
  roundLargeValues?: boolean;
}

export const TrendMetric = ({
  value,
  trend,
  className = '',
  size = 'default',
  type,
  isInverted = false,
  useNeutral = false,
  roundLargeValues = false,
}: TrendMetricProps) => {
  const iconSize = type === 'chip' ? 'h-3 w-3' : size === 'small' ? 'h-2 w-2' : 'h-4 w-4';
  const isPositive = isInverted ? value <= 0 : value >= 0;
  const hasSecondaryText = className.includes('text-secondary');

  const getColorClasses = () => {
    if (hasSecondaryText) {
      return {
        text: 'text-secondary',
        bg: 'bg-status-neutral-950',
        shadow: 'shadow-status-neutral',
      };
    }
    if (useNeutral) {
      return {
        text: 'text-secondary',
        bg: 'bg-status-neutral-950',
        shadow: 'shadow-status-neutral',
      };
    }
    if (type === 'chip') {
      return {
        text: isPositive ? 'text-emerald-400' : 'text-red-400',
        bg: isPositive ? 'bg-status-success-950' : 'bg-status-error-950',
        shadow: isPositive ? 'shadow-status-success' : 'shadow-status-error',
      };
    }
    return {
      text: isPositive ? 'text-emerald-400' : 'text-red-400',
      bg: '', // non-chip doesn't need background
      shadow: '', // non-chip doesn't need shadow
    };
  };

  const colors = getColorClasses();

  return (
    <div
      className={`flex items-center gap-0.5 ${className} ${
        type === 'chip' ? `pr-1.5 py-1 rounded-full font-bold` : ''
      }`}
    >
      {trend === 'up' ? (
        <ArrowUpRight className={`${iconSize} ${colors.text}`} />
      ) : trend === 'down' ? (
        <ArrowDownRight className={`${iconSize} ${colors.text}`} />
      ) : (
        <ArrowRight className={`${iconSize} ${colors.text}`} />
      )}
      <BodySmall className={`${colors.text} leading-none`}>
        {formatPercentage(value, { decimals: Math.abs(value) < 10 ? 1 : 0 })}
      </BodySmall>
    </div>
  );
};
