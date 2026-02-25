import { QAFlagCard } from './QAFlagCard';
import { QA_FLAG_CONFIGS, QAFlagType } from '../constants';

interface QAMetric {
  count: number;
  percentage: number;
}

interface QAMetricsData {
  metrics: {
    hallucinations: QAMetric;
    dwr_unresolved: QAMetric;
    poor_performance: QAMetric;
    high_latency: QAMetric;
  };
  total_tickets: number;
}

interface QAMetricsGridProps {
  metricsData: QAMetricsData | undefined;
  isLoading: boolean;
  selectedFlags: string[];
  onFlagClick: (flagId: string) => void;
}

export const QAMetricsGrid: React.FC<QAMetricsGridProps> = ({
  metricsData,
  isLoading,
  selectedFlags,
  onFlagClick,
}) => {
  // Map QAFlagType enum values (already snake_case) to backend metrics
  const getMetricForFlag = (flagId: QAFlagType): QAMetric => {
    if (!metricsData) return { count: 0, percentage: 0 };

    const metric = metricsData.metrics[flagId as keyof typeof metricsData.metrics];

    if (!metric) {
      console.warn(`[QAMetricsGrid] Missing metric for flag: ${flagId}`);
      return { count: 0, percentage: 0 };
    }

    return metric;
  };

  if (isLoading) {
    return (
      <div className="mb-6">
        <div className="grid grid-cols-4 gap-4">
          {QA_FLAG_CONFIGS.map((flag) => (
            <div
              key={flag.id}
              className="h-[140px] bg-gradient-to-t from-slate-500/10 to-transparent backdrop-blur-xl rounded-xl animate-pulse border border-slate-700/30"
            />
          ))}
        </div>
      </div>
    );
  }

  // Only show percentages for specific flags
  const showPercentageFor = [
    QAFlagType.POOR_PERFORMANCE,
    QAFlagType.DWR_UNRESOLVED,
    QAFlagType.HALLUCINATIONS,
  ];

  return (
    <div className="mb-6">
      {/* All 4 cards in one row */}
      <div className="grid grid-cols-4 gap-4">
        {QA_FLAG_CONFIGS.map((flag) => {
          const metric = getMetricForFlag(flag.id);
          return (
            <QAFlagCard
              key={flag.id}
              label={flag.label}
              icon={flag.icon}
              total={metric.count}
              p0Count={0} // TODO: Add P0 count to backend endpoint
              percentage={showPercentageFor.includes(flag.id) ? metric.percentage : undefined}
              color={flag.color}
              isSelected={selectedFlags.includes(flag.id)}
              onClick={() => onFlagClick(flag.id)}
              tooltip={flag.tooltip}
            />
          );
        })}
      </div>
    </div>
  );
};
