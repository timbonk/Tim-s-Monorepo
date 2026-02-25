import { ArrowUpRight, ArrowDownRight, ArrowRight, Activity, Briefcase, Clock } from 'lucide-react';
import React from 'react';
import { ChartHeader } from '@/components/charts/components/ChartHeader';
import { ChartSkeleton } from '@/components/charts/components/ChartSkeleton';
import { stringToSentenceCase } from '@/lib/strings/stringToSentenceCase';
import { cn } from '@/lib/utils';
import { ValueChangeDirection } from '@/app/(dashboard)/dashboard/components/charts/DashboardMetric';
import { Body, BodySmall } from '@/components/typography/brand';
import { useAtomValue } from 'jotai';
import { globalTicketFilterAtom } from '@/jotai/dashboard';
import { DateRangeValue } from '@/components/ui/date-range-picker';
import { MetricChartData, ChartOnClickParams } from '@/app/utils/charts';
import { formatNumber } from '@/app/utils/numbers/formatNumber';
import { formatPercentage } from '@/app/utils/numbers/formatPercentage';
import { formatDuration } from '@/app/(dashboard)/utils';

interface Stat {
  name: string;
  stat: string;
  previousStat: string;
  change: string;
  direction: ValueChangeDirection;
}

export const StatSummaryItem: React.FC<{
  stat?: Stat;
  isLoading: boolean;
  height?: number;
  onClick?: () => void;
  className?: string;
  customIcon?: React.ReactNode;
  customBg?: string;
  comparisonData?: MetricChartData[];
  mainMetricOnClick?: ChartOnClickParams;
}> = ({
  stat,
  isLoading,
  height,
  onClick,
  className,
  customIcon,
  customBg,
  comparisonData,
  mainMetricOnClick,
}) => {
  const globalTicketFilter = useAtomValue(globalTicketFilterAtom);
  const lookback = globalTicketFilter.time_range.lookback;

  if (isLoading) {
    return (
      <ChartSkeleton className="h-[100px] w-full rounded-xl bg-background-secondary/70 backdrop-blur-md" />
    );
  }

  if (!isLoading && !stat) return null;

  const iconData = customIcon
    ? { icon: customIcon, bg: customBg }
    : {
        icon: <Activity className="text-white" size={24} />,
        bg: 'bg-gradient-to-br from-slate-500/40 to-slate-500/60',
      };
  const changeColor =
    stat?.direction === 'up'
      ? 'text-emerald-400'
      : stat?.direction === 'down'
        ? 'text-red-400'
        : 'text-secondary';

  const hasComparison =
    comparisonData && comparisonData.length > 0 && !stat?.name?.toLowerCase().includes('live');
  const mainVersion = mainMetricOnClick?.versions?.[0];

  return (
    <div
      key={stat?.name}
      className={cn(
        'px-6 py-5 bg-gradient-to-t from-neutral-400/10 dark:from-slate-500/10 to-transparent backdrop-blur-xl rounded-xl flex flex-col justify-between shadow-lg border border-border/30',
        onClick &&
          'hover:from-neutral-400/15 dark:hover:from-slate-500/15 hover:to-transparent hover:cursor-pointer transition-all duration-200',
        !height && 'h-full',
        className,
      )}
      style={height ? { height: `${height}px` } : undefined}
      onClick={onClick}
    >
      {/* Icon and Title */}
      <div className="flex">
        <div
          className={`rounded-xl p-3 ${iconData.bg} mr-3 flex items-center justify-center shadow-md`}
        >
          {iconData.icon}
        </div>
      </div>
      <div>
        <Body className="mb-1 text-secondary">{stringToSentenceCase(stat?.name)}</Body>
        {/* Metric */}
        {!hasComparison ? (
          <div className="flex flex-col items-start justify-center flex-1">
            <div className={cn('text-3xl font-bold text-primary', className)}>
              {stat?.stat || 0}
            </div>
            {/* Change percentage below metric */}
            {stat?.previousStat ? (
              <div className={cn('flex items-center mt-1')}>
                <span className={cn(changeColor, 'flex items-center')}>
                  {stat?.direction === 'up' ? (
                    <ArrowUpRight aria-hidden="true" className="mr-1 size-4 shrink-0 self-center" />
                  ) : stat?.direction === 'down' ? (
                    <ArrowDownRight
                      aria-hidden="true"
                      className="mr-1 size-4 shrink-0 self-center"
                    />
                  ) : (
                    <ArrowRight aria-hidden="true" className="mr-1 size-4 shrink-0 self-center" />
                  )}
                  <BodySmall>{stat?.change}</BodySmall>
                </span>
                <BodySmall className="ml-1 text-secondary">
                  from{' '}
                  {lookback === DateRangeValue.LAST_1_MONTH
                    ? 'last month'
                    : lookback === DateRangeValue.LAST_1_WEEK
                      ? 'last week'
                      : lookback === DateRangeValue.LAST_1_DAY
                        ? 'previous day'
                        : lookback === DateRangeValue.LAST_6_HOURS
                          ? 'previous 6 hours'
                          : lookback === DateRangeValue.LAST_1_HOUR
                            ? 'previous hour'
                            : 'prior period'}
                </BodySmall>
              </div>
            ) : (
              <BodySmall className="ml-1 text-secondary">-</BodySmall>
            )}
          </div>
        ) : (
          /* Two metrics side by side with vertical divider */
          <div className="flex gap-3 flex-1">
            {/* Main version */}
            <div className="flex-1 flex flex-col">
              {mainVersion && (
                <div className="text-xs font-medium text-secondary mb-1">v{mainVersion}</div>
              )}
              <div className={cn('text-2xl font-bold text-primary', className)}>
                {stat?.stat || 0}
              </div>
              <div className="h-6 flex items-center mt-1">
                {stat?.previousStat ? (
                  <span className={cn(changeColor, 'flex items-center')}>
                    {stat?.direction === 'up' ? (
                      <ArrowUpRight
                        aria-hidden="true"
                        className="mr-1 size-4 shrink-0 self-center"
                      />
                    ) : stat?.direction === 'down' ? (
                      <ArrowDownRight
                        aria-hidden="true"
                        className="mr-1 size-4 shrink-0 self-center"
                      />
                    ) : (
                      <ArrowRight aria-hidden="true" className="mr-1 size-4 shrink-0 self-center" />
                    )}
                    <BodySmall>{stat?.change}</BodySmall>
                  </span>
                ) : null}
              </div>
            </div>

            {/* Vertical divider */}
            <div className="w-px bg-border/50 self-stretch" />

            {/* Comparison version */}
            {comparisonData.map((item, index) => {
              const version = item.on_click?.versions?.[0];
              const isPercentage = item.unit === 'percentage';
              const isDuration = item.unit === 'duration';
              const isMilliseconds = item.unit === 'milliseconds';

              const valueFormatted = isPercentage
                ? formatPercentage(item.value, {
                    decimals: item.value !== 100 ? 1 : 0,
                  })
                : isDuration
                  ? formatDuration(item.value)
                  : isMilliseconds
                    ? `${item.value}ms`
                    : formatNumber(item.value);

              const changeFormatted = formatPercentage(item.change_percentage, {
                decimals: Math.abs(item.change_percentage) < 10 ? 1 : 0,
              });

              const itemChangeColor =
                item.trend === 'up'
                  ? 'text-emerald-400'
                  : item.trend === 'down'
                    ? 'text-red-400'
                    : 'text-secondary';

              return (
                <div key={index} className="flex-1 flex flex-col">
                  {version && (
                    <div className="text-xs font-medium text-secondary mb-1">v{version}</div>
                  )}
                  <div className={cn('text-2xl font-bold text-primary', className)}>
                    {valueFormatted}
                  </div>
                  <div className="h-6 flex items-center mt-1">
                    {item.previous_value !== undefined ? (
                      <span className={cn(itemChangeColor, 'flex items-center')}>
                        {item.trend === 'up' ? (
                          <ArrowUpRight
                            aria-hidden="true"
                            className="mr-1 size-4 shrink-0 self-center"
                          />
                        ) : item.trend === 'down' ? (
                          <ArrowDownRight
                            aria-hidden="true"
                            className="mr-1 size-4 shrink-0 self-center"
                          />
                        ) : (
                          <ArrowRight
                            aria-hidden="true"
                            className="mr-1 size-4 shrink-0 self-center"
                          />
                        )}
                        <BodySmall>{changeFormatted}</BodySmall>
                      </span>
                    ) : null}
                  </div>
                </div>
              );
            })}
          </div>
        )}
      </div>
    </div>
  );
};
