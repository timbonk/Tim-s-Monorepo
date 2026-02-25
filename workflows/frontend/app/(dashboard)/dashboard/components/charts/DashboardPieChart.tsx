import React from 'react';
import { PieChart, PieChartItem } from '@/components/charts/charts/PieChart';
import { PieChartData, ChartOnClickParams } from '@/app/utils/charts';
import { ChartHeader } from '@/components/charts/components/ChartHeader';
import { convertDashboardToTrendMetric } from '@/lib/dashboard/metrics';
import { useTickets } from '@/app/(dashboard)/tickets/hooks/useTicketsTable';
import { DEFAULT_TIMEZONE } from '@/utils/constants';
import { globalTicketFilterAtom } from '@/jotai/dashboard';
import { useAtomValue } from 'jotai';
import { ComparisonPieChartData } from '@/types/comparison';

interface DashboardPieChartProps {
  chart: PieChartData;
  title: string;
  isShowLegend?: boolean;
  height?: number;
  gauge?: boolean;
  comparisonData?: ComparisonPieChartData[];
}

export const DashboardPieChart: React.FC<DashboardPieChartProps> = ({
  chart,
  title,
  isShowLegend,
  height,
  gauge,
  comparisonData,
}) => {
  const globalTicketFilter = useAtomValue(globalTicketFilterAtom);
  const { handleFilterTicketsTableFromMetric } = useTickets();

  const mappedData: PieChartItem[] = chart.chart_data.map((item) => ({
    ...item,
    name: String(item.label),
    color: item.color,
    percentage: item.value_percentage || 0,
    value: item.value || 0,
  }));
  const labelToItemDataMap: Record<string, ChartOnClickParams> = React.useMemo(
    () =>
      chart.chart_data.reduce<Record<string, ChartOnClickParams>>(
        (acc, item) => {
          if (item.label) acc[item.label] = item.on_click || {};
          return acc;
        },
        {} as Record<string, ChartOnClickParams>,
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
    <PieChart
      data={mappedData}
      comparisonData={comparisonData}
      header={<ChartHeader title={title} metrics={trendMetrics} />}
      showLegend={isShowLegend}
      timezone={chart.timezone || DEFAULT_TIMEZONE}
      showPercentage
      height={height}
      gauge={gauge}
      onItemClick={(item) => {
        const itemData = labelToItemDataMap[item];
        if (itemData) {
          // Include agent template and agent versions from global filter
          const enhancedPayload = {
            ...itemData,
            selected_agent_template_id: globalTicketFilter.selected_agent_template_id,
            agent_versions: globalTicketFilter.agent_versions,
          };
          handleFilterTicketsTableFromMetric(enhancedPayload);
        }
      }}
    />
  );
};
