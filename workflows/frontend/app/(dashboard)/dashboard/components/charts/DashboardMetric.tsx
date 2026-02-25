import { formatDuration } from '@/app/(dashboard)/utils';
import { StatSummaryItem } from '../../../../../components/cards/metrics/StatSummary';
import { formatNumber } from '../../../../utils/numbers';
import { formatPercentage } from '../../../../utils/numbers/formatPercentage';
import { useTickets } from '@/app/(dashboard)/tickets/hooks/useTicketsTable';
import { BaseChart, MetricChartData, DashboardChart, ChartFilter } from '@/app/utils/charts';
import { getStatSummaryVisuals } from './chartUtils';
import { globalTicketFilterAtom } from '@/jotai/dashboard';
import { useAtomValue } from 'jotai';

export type ValueChangeDirection = 'constant' | 'up' | 'down';

interface DashboardMetricProps {
  type: DashboardChart;
  chart: MetricChartData & { filters?: ChartFilter[]; average_by_field?: string };
  isLoading?: boolean;
  height?: number;
  className?: string;
}

export const DashboardMetric = ({ chart, isLoading, height, className }: DashboardMetricProps) => {
  const globalTicketFilter = useAtomValue(globalTicketFilterAtom);
  const { label, value, previous_value, unit, trend, on_click, change_percentage, filters } = chart;

  const { handleFilterTicketsTableFromMetric } = useTickets();

  const isPercentage = unit === 'percentage';
  const isDuration = unit === 'duration';
  const isMilliseconds = unit === 'milliseconds';

  const isGigaE2E = (() => {
    // Detect our two new E2E average-by fields on filters or from preview extra data
    const fields = (filters || []).map((f) => f.field);
    const previewAvgBy = chart.average_by_field;
    return (
      fields.includes('average_latency') ||
      fields.includes('p95_latency') ||
      previewAvgBy === 'average_latency' ||
      previewAvgBy === 'p95_latency'
    );
  })();

  const currentStatFormatted = isPercentage
    ? formatPercentage(value, { decimals: value !== 100 ? 1 : 0 })
    : isDuration && isGigaE2E
      ? `${Number(value).toFixed(2)}s`
      : isDuration
        ? formatDuration(value)
        : isMilliseconds
          ? `${value}ms`
          : formatNumber(value);

  const previousStatFormatted = previous_value
    ? isPercentage
      ? formatPercentage(previous_value, { decimals: 1 })
      : isDuration && isGigaE2E
        ? `${Number(previous_value).toFixed(2)}s`
        : isDuration
          ? formatDuration(previous_value)
          : isMilliseconds
            ? `${previous_value}ms`
            : formatNumber(previous_value || 0)
    : null;

  const changeFormatted = formatPercentage(change_percentage, {
    decimals: Math.abs(change_percentage) < 10 ? 1 : 0,
  });

  const constructedStat = {
    name: label,
    stat: currentStatFormatted,
    previousStat: previousStatFormatted || '',
    change: changeFormatted,
    direction: trend,
  };

  const visuals = getStatSummaryVisuals(filters || [], globalTicketFilter);

  const handleClick = () => {
    if (!on_click) return;

    // Include agent template and agent versions from global filter
    const enhancedPayload = {
      ...on_click,
      selected_agent_template_id: globalTicketFilter.selected_agent_template_id,
      agent_versions: globalTicketFilter.agent_versions,
    };

    handleFilterTicketsTableFromMetric(enhancedPayload);
  };

  return (
    <StatSummaryItem
      isLoading={isLoading || false}
      stat={constructedStat}
      height={height}
      onClick={on_click && handleClick}
      className={className}
      customIcon={visuals?.icon}
      customBg={visuals?.bg}
      comparisonData={chart.comparison_data}
      mainMetricOnClick={on_click}
    />
  );
};
