'use client';

import { DashboardLineChart } from '../../dashboard/components/charts/DashboardLineChart';
import { QAFlagType } from '../constants';
import { getChartHeight } from '../../dashboard/components/charts/chartUtils';
import { FilterableTicketsTable } from './FilterableTicketsTable';
import { MultiLineChartData } from '@/app/utils/charts';

interface QAMetricDrilldownProps {
  flagType: QAFlagType;
  chartData:
    | {
        id: string;
        title: string;
        data: MultiLineChartData;
        is_show_legend?: boolean;
      }
    | undefined;
}

export const QAMetricDrilldown: React.FC<QAMetricDrilldownProps> = ({ flagType, chartData }) => {
  return (
    <div className="flex flex-col h-full">
      {/* Expanded Chart */}
      {chartData ? (
        <div className="mb-4 flex-shrink-0">
          <DashboardLineChart
            chart={chartData.data}
            title={chartData.title}
            isShowLegend={chartData.is_show_legend}
            height={getChartHeight({ h: 3 })}
            autoScaleYAxis={true}
          />
        </div>
      ) : (
        <div className="flex items-center justify-center h-[200px] text-slate-400 mb-4 flex-shrink-0">
          <div className="text-center">
            <p>No chart data available</p>
          </div>
        </div>
      )}

      {/* Tickets Table - flex-1 fills remaining space */}
      <div className="flex-1 min-h-0">
        <FilterableTicketsTable flagType={flagType} />
      </div>
    </div>
  );
};
