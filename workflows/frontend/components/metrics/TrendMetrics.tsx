import { formatNumber } from '@/app/utils/numbers';
import { type TrendMetric } from './types';
import { TrendMetric as TrendMetricComponent } from './TrendMetric';
import { formatPercentage } from '@/app/utils/numbers/formatPercentage';
import { stringToSentenceCase } from '@/lib/strings/stringToSentenceCase';
import { formatDuration } from '@/app/(dashboard)/utils';
import { MetricChartDataUnit } from '@/app/utils/charts';
import { BodySmall } from '../typography/brand';

export interface TrendMetricsProps {
  metrics: TrendMetric[];
  className?: string;
  size?: 'small' | 'default';
  useNeutral?: boolean;
}

export const TrendMetrics = ({
  metrics,
  className,
  size = 'default',
  useNeutral,
}: TrendMetricsProps) => {
  // Extract version from label if present (format: "Label (vX.X)")
  const extractVersion = (label: string) => {
    const match = label.match(/\(v([\d.]+)\)$/);
    return match ? match[1] : null;
  };

  // Remove version from label
  const stripVersion = (label: string) => {
    return label.replace(/\s*\(v[\d.]+\)$/, '');
  };

  // Group metrics by version
  const groupedMetrics = metrics.reduce(
    (acc, metric) => {
      const version = extractVersion(metric.label);
      const key = version || 'no-version';
      if (!acc[key]) {
        acc[key] = { version, metrics: [] };
      }
      acc[key].metrics.push(metric);
      return acc;
    },
    {} as Record<string, { version: string | null; metrics: typeof metrics }>,
  );

  const groups = Object.values(groupedMetrics);
  const hasMultipleVersions = groups.length > 1 && groups.some((g) => g.version !== null);

  return (
    <div className={`flex ${className}`}>
      {groups.map((group, groupIndex) => (
        <>
          <div key={groupIndex} className="flex flex-col gap-0.5">
            {hasMultipleVersions && group.version && (
              <div className="text-xs font-medium text-secondary mb-1 mt-3">v{group.version}</div>
            )}
            <div className="flex gap-4">
              {group.metrics.map((metric, i) => {
                const labelWithoutVersion = stripVersion(metric.label);

                return (
                  <div key={i} className="flex flex-col items-start">
                    <div className="flex items-center gap-2 mt-1">
                      <span className={`text-3xl font-bold text-primary`}>
                        {typeof metric.value === 'string'
                          ? metric.value
                          : metric.unit === MetricChartDataUnit.PERCENTAGE
                            ? formatPercentage(metric.value)
                            : metric.unit === MetricChartDataUnit.DURATION
                              ? formatDuration(metric.value)
                              : formatNumber(metric.value, {
                                  compact: !metric.isPercentage,
                                })}
                      </span>
                      <TrendMetricComponent
                        value={metric.change}
                        type={metric.type}
                        trend={
                          metric.direction === 'increase'
                            ? 'up'
                            : metric.direction === 'decrease'
                              ? 'down'
                              : 'constant'
                        }
                        size={size}
                        isInverted={metric.isInverted}
                        useNeutral={useNeutral}
                      />
                    </div>
                    <div className="flex items-center gap-1.5 mb-1">
                      <BodySmall className="text-secondary break-words whitespace-normal max-w-[180px]">
                        {stringToSentenceCase(labelWithoutVersion)}
                      </BodySmall>
                    </div>
                  </div>
                );
              })}
            </div>
          </div>
          {groupIndex < groups.length - 1 && (
            <div className="w-px bg-border/50 self-stretch mx-3" />
          )}
        </>
      ))}
    </div>
  );
};
