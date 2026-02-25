import React from 'react';
import { MultiLineChart } from '../../../../../components/charts/charts/MultiLineChart';
import {
  MultiLineChartData,
  ChartOnClickParams,
  MultiLineChartYAxisType,
} from '@/app/utils/charts';
import { convertTimeToString } from '@/lib/numbers/convertTimeToString';
import { useAtomValue } from 'jotai';
import { globalTicketFilterAtom } from '@/jotai/dashboard';
import { useTimezone } from '@/hooks/use-timezone';
import { convertDashboardToTrendMetric } from '@/lib/dashboard/metrics';
import { ChartHeader } from '@/components/charts/components/ChartHeader';
import { SeriesItems } from '@/app/utils/charts';
import { useTickets } from '@/app/(dashboard)/tickets/hooks/useTicketsTable';
import { DEFAULT_TIMEZONE } from '@/utils/constants';
import { formatDurationMs } from '@/lib/formatters/formatMs';
import { formatNumber } from '@/app/utils/numbers';
import { ComparisonLineChartData } from '@/types/comparison';

interface DashboardLineChartProps {
  chart: MultiLineChartData;
  title: string;
  isShowLegend?: boolean;
  height?: number;
  autoScaleYAxis?: boolean; // Auto-scale Y-axis to data range instead of fixed 0-100%
  comparisonData?: ComparisonLineChartData[];
}

export const DashboardLineChart: React.FC<DashboardLineChartProps> = ({
  chart,
  title,
  isShowLegend,
  height,
  autoScaleYAxis = false,
  comparisonData,
}) => {
  const timezone = useTimezone();
  const globalTicketFilter = useAtomValue(globalTicketFilterAtom);
  const { handleFilterTicketsTableFromMetric } = useTickets();
  const transformedSeries: SeriesItems[] = chart.chart_data.map((seriesItem) => ({
    name: seriesItem.name,
    data: seriesItem.data.map((dataPoint) => ({
      timestamp: dataPoint.label as number,
      value: dataPoint.value,
    })),
    change: 0, // unused
    current: 0, // unused
    previous: 0, // unused
    trend: '', // unused
  }));

  // Transform comparison data if present
  const transformedComparisonSeries: SeriesItems[] | undefined = React.useMemo(() => {
    if (!comparisonData || comparisonData.length === 0) return undefined;

    const comparisonChartData = comparisonData[0]?.chart_data;
    if (!comparisonChartData) return undefined;

    return comparisonChartData.map((seriesItem) => ({
      name: seriesItem.name,
      data: seriesItem.data.map((dataPoint) => ({
        timestamp: dataPoint.label as number,
        value: dataPoint.value,
      })),
      change: 0, // unused
      current: 0, // unused
      previous: 0, // unused
      trend: '', // unused
    }));
  }, [comparisonData]);

  // Extract versions for tooltip
  const mainVersion = React.useMemo(() => {
    const version = chart?.metrics?.[0]?.versions?.[0];
    return version === null ? 'Draft' : version?.toString();
  }, [chart?.metrics]);

  const comparisonVersion = React.useMemo(() => {
    const version = comparisonData?.[0]?.metrics?.[0]?.versions?.[0];
    return version === null ? 'Draft' : version?.toString();
  }, [comparisonData]);

  const seriesNameToOnClick = React.useMemo(
    () =>
      chart.chart_data.reduce<Map<string, ChartOnClickParams>>(
        (acc, item) => acc.set(item.name, item.on_click || {}),
        new Map<string, ChartOnClickParams>(),
      ),
    [chart.chart_data],
  );

  // Convert metrics to TrendMetric format with version labels
  const trendMetrics = React.useMemo(() => {
    return (
      chart?.metrics?.map((metric) => {
        const trendMetric = convertDashboardToTrendMetric(metric);
        const version = metric.versions?.[0];
        // Add version label if present
        if (version) {
          return {
            ...trendMetric,
            label: `${trendMetric.label} (v${version})`,
          };
        }
        return trendMetric;
      }) || []
    );
  }, [chart?.metrics]);

  return (
    <MultiLineChart
      id="dashboard-line-chart-static-id"
      timeRange={globalTicketFilter.time_range.lookback}
      timeRangeStart={globalTicketFilter.time_range.start_time}
      timeRangeEnd={globalTicketFilter.time_range.end_time}
      header={<ChartHeader title={title} metrics={trendMetrics} />}
      series={transformedSeries}
      comparisonSeries={transformedComparisonSeries}
      comparisonVersion={comparisonVersion}
      mainVersion={mainVersion}
      timezone={chart.timezone || timezone || DEFAULT_TIMEZONE}
      isLoading={false}
      isShowLegend={isShowLegend}
      percentage={
        chart.y_axis === MultiLineChartYAxisType.PERCENTAGE ||
        chart.y_axis === MultiLineChartYAxisType.PERCENTAGE_DECIMAL
      }
      minDomain={
        chart.y_axis === MultiLineChartYAxisType.PERCENTAGE && !autoScaleYAxis ? 0 : undefined
      }
      maxDomain={
        chart.y_axis === MultiLineChartYAxisType.PERCENTAGE && !autoScaleYAxis ? 100 : undefined
      }
      valueKey={{
        name: 'value',
        formatter: (value) => {
          if (chart.y_axis === MultiLineChartYAxisType.PERCENTAGE_DECIMAL) {
            return typeof value === 'string' ? value : `${value.toFixed(1)}%`;
          }
          if (chart.y_axis === MultiLineChartYAxisType.PERCENTAGE) {
            return typeof value === 'string' ? value : `${Math.round(value)}%`;
          }
          if (chart.y_axis === MultiLineChartYAxisType.DURATION_MS) {
            return formatDurationMs(value);
          }
          if (chart.y_axis === MultiLineChartYAxisType.COUNT) {
            return isNaN(value) ? '0' : formatNumber(value, { compact: true });
          }
          return convertTimeToString(Number(value), {
            format: 'full',
            longNames: false,
            showSeconds: true,
            maxUnits: 2,
          });
        },
      }}
      valueFormatter={(value) => {
        if (chart.y_axis === MultiLineChartYAxisType.PERCENTAGE_DECIMAL) {
          return typeof value === 'string' ? value : `${value.toFixed(2)}%`;
        }
        if (chart.y_axis === MultiLineChartYAxisType.PERCENTAGE) {
          return typeof value === 'string' ? value : `${Math.round(value)}%`;
        }
        if (chart.y_axis === MultiLineChartYAxisType.DURATION_MS) {
          return formatDurationMs(value);
        }
        if (chart.y_axis === MultiLineChartYAxisType.COUNT) {
          return isNaN(value) ? '0' : formatNumber(value, { compact: true });
        }
        return convertTimeToString(value, {
          useDecimal: true,
        });
      }}
      height={(height ?? 350) + ((chart?.metrics?.length ?? 0) > 0 ? 0 : 68)}
      onLineClick={(itemName) => {
        const payload = seriesNameToOnClick.get(itemName);
        if (payload) {
          // Include agent template and agent versions from global filter
          const enhancedPayload = {
            ...payload,
            selected_agent_template_id: globalTicketFilter.selected_agent_template_id,
            agent_versions: globalTicketFilter.agent_versions,
          };
          handleFilterTicketsTableFromMetric(enhancedPayload);
        }
      }}
    />
  );
};
