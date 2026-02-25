import { BarItem, SingleStackedBarChart } from '@/components/charts/charts/SingleStackedBarChart';
import { DistributionTableData } from '@/app/utils/charts';
import React from 'react';
import { ChartHeader } from '@/components/charts/components/ChartHeader';
import { ValueChangeDirection } from './DashboardMetric';

interface DashboardPieChartProps {
  chart: DistributionTableData;
  title: string;
  comparisonData?: DistributionTableData[];
  // When true, disables clicking rows (used for Intents Drill Down view)
  disableClick?: boolean;
  // Explicit height from grid layout for consistent sizing
  height?: number;
}

export const DashboardDistributionTable: React.FC<DashboardPieChartProps> = ({
  chart,
  title,
  comparisonData,
  disableClick,
  height,
}) => {
  const transformedData: BarItem[] = chart.chart_data.map((item) => {
    let trend: ValueChangeDirection = 'constant';
    if (item.change !== undefined && item.change !== null) {
      if (item.change > 0) {
        trend = 'up';
      } else if (item.change < 0) {
        trend = 'down';
      }
    }
    return {
      name: String(item.label),
      total_count: item.value,
      percentage_change:
        item.change !== undefined && item.change !== null
          ? parseFloat(item.change.toFixed(2))
          : undefined,
      trend: trend,
      onClick: disableClick ? undefined : item.on_click,
    };
  });

  return (
    <SingleStackedBarChart
      data={transformedData}
      header={<ChartHeader title={title} />}
      className="h-full"
      comparisonData={comparisonData}
      height={height}
    />
  );
};
