import React from 'react';
import { Card, CardContent, CardHeader } from '@/components/ui/card';
import { getChartColor } from '@/lib/charts/colors';
import { TrendMetric } from '@/components/metrics/TrendMetric';
import { LegendItem } from '@/components/charts/components/LegendItem';
import { formatNumber } from '@/app/utils/numbers';
import { formatPercentage } from '@/app/utils/numbers/formatPercentage';
import { ChartSkeleton } from '@/components/charts/components/ChartSkeleton';
import { NoResults } from '../components/NoResults';
import { stringToSentenceCase } from '@/lib/strings/stringToSentenceCase';
import { truncateString } from '@/lib/strings/truncateString';
import { ChartHeader } from '../components/ChartHeader';
import { useTickets } from '@/app/(dashboard)/tickets/hooks/useTicketsTable';
import { ChartOnClickParams, DistributionTableData } from '@/app/utils/charts';
import { globalTicketFilterAtom } from '@/jotai/dashboard';
import { useAtomValue } from 'jotai';
import { isOlderVersion } from '@/lib/versions/compareVersions';

export interface BarItem {
  name: string;
  total_count?: number;
  total_percentage?: number;
  percentage_change?: number;
  trend?: string;
  onClick?: ChartOnClickParams;
  comparison?: {
    name: string;
    value: number;
    on_click?: ChartOnClickParams;
    change?: number;
  };
}

export interface SingleStackedBarChartProps {
  data: BarItem[];
  header: React.ReactNode;
  className?: string;
  isLoading?: boolean;
  height?: number;
  comparisonData?: DistributionTableData[];
}

export const SingleStackedBarChart = ({
  data,
  header,
  className = '',
  isLoading,
  height,
  comparisonData,
}: SingleStackedBarChartProps) => {
  const { handleFilterTicketsTableFromMetric } = useTickets();
  const globalTicketFilter = useAtomValue(globalTicketFilterAtom);

  if (isLoading) {
    return <ChartSkeleton />;
  }

  // Check if we have comparison data
  const hasComparison =
    comparisonData && comparisonData.length > 0 && comparisonData[0]?.chart_data;

  // Extract version numbers
  const mainVersion = data[0]?.onClick?.versions?.[0];
  const comparisonVersion = hasComparison
    ? comparisonData[0].chart_data[0]?.on_click?.versions?.[0]
    : undefined;

  // Determine which dataset should be shown first (older version should be on top)
  // Use semantic version comparison to correctly handle versions like 1.2 vs 1.10
  const shouldSwapOrder =
    hasComparison &&
    comparisonVersion !== undefined &&
    mainVersion !== undefined &&
    isOlderVersion(mainVersion, comparisonVersion);

  // Prepare comparison bar data if available
  let comparisonBarData: BarItem[] | null = null;

  if (hasComparison) {
    const comparisonChart = comparisonData[0];
    comparisonBarData = comparisonChart.chart_data.map((compItem) => ({
      name: typeof compItem.label === 'number' ? compItem.label.toString() : String(compItem.label),
      total_count: compItem.value || 0,
      percentage_change: compItem.change,
      trend: (compItem.change ?? 0) > 0 ? 'up' : (compItem.change ?? 0) < 0 ? 'down' : 'constant',
      onClick: compItem.on_click,
    }));
  }

  const totalCount = data.reduce((sum, item) => sum + (item.total_count ?? 0), 0);
  const comparisonTotalCount = comparisonBarData
    ? comparisonBarData.reduce((sum, item) => sum + (item.total_count ?? 0), 0)
    : 0;

  const dataWithFixedPercentages = data.map((item) => ({
    ...item,
    name: stringToSentenceCase(item.name),
    fixed_percentage: ((item.total_count ?? 0) / totalCount) * 100,
  }));

  const comparisonDataWithPercentages = comparisonBarData
    ? comparisonBarData.map((item) => ({
        ...item,
        name: stringToSentenceCase(item.name),
        fixed_percentage: ((item.total_count ?? 0) / comparisonTotalCount) * 100,
      }))
    : null;

  if (dataWithFixedPercentages?.length === 0) {
    return <NoResults />;
  }

  return (
    <Card
      className={`p-2 bg-gradient-to-t from-neutral-400/10 dark:from-slate-500/10 to-transparent backdrop-blur-xl rounded-xl flex flex-col justify-between shadow-lg border border-border/30 transition-all duration-100 overflow-hidden ${!height ? 'h-full' : ''}`}
      style={height ? { height: `${height}px` } : undefined}
    >
      <CardHeader className="pt-4 pb-[10px] relative overflow-x-hidden">
        <div className="w-full flex justify-between items-start">
          <div className="flex-1">
            <div className="w-full">
              <ChartHeader title={header} />
            </div>
          </div>
        </div>
      </CardHeader>
      <CardContent className="p-6 pt-0 flex-1 overflow-hidden flex flex-col flex-grow">
        {/* First bar (v1 - should be on top) */}
        {!shouldSwapOrder && hasComparison && comparisonDataWithPercentages && (
          <div className="mb-4">
            <div className="flex items-center gap-2 mb-2">
              <span className="text-purple-400 text-sm font-medium">v{comparisonVersion}</span>
            </div>
            <div className="flex rounded-md overflow-hidden h-8">
              {comparisonDataWithPercentages.map((item, index) => (
                <div
                  key={index}
                  className="h-full group relative"
                  style={{
                    backgroundColor: getChartColor(index),
                    width: `${item.fixed_percentage}%`,
                  }}
                >
                  <div className="absolute bottom-full mb-1 left-1/2 transform -translate-x-1/2 opacity-0 group-hover:opacity-100 transition-opacity bg-background-secondary text-primary text-xs rounded py-1 px-2 pointer-events-none">
                    {formatPercentage(item.fixed_percentage)}
                  </div>
                </div>
              ))}
            </div>
          </div>
        )}

        {shouldSwapOrder && (
          <div className="mb-4">
            <div className="flex items-center gap-2 mb-2">
              <span className="text-purple-400 text-sm font-medium">v{mainVersion}</span>
            </div>
            <div className="flex rounded-md overflow-hidden h-8">
              {dataWithFixedPercentages.map((item, index) => (
                <div
                  key={index}
                  className="h-full group relative"
                  style={{
                    backgroundColor: getChartColor(index),
                    width: `${item.fixed_percentage}%`,
                  }}
                >
                  <div className="absolute bottom-full mb-1 left-1/2 transform -translate-x-1/2 opacity-0 group-hover:opacity-100 transition-opacity bg-background-secondary text-primary text-xs rounded py-1 px-2 pointer-events-none">
                    {formatPercentage(item.fixed_percentage)}
                  </div>
                </div>
              ))}
            </div>
          </div>
        )}

        {/* Second bar (v1.1 - should be on bottom) */}
        {shouldSwapOrder && hasComparison && comparisonDataWithPercentages && (
          <div className="mb-6">
            <div className="flex items-center gap-2 mb-2">
              <span className="text-purple-400 text-sm font-medium">v{comparisonVersion}</span>
            </div>
            <div className="flex rounded-md overflow-hidden h-8">
              {comparisonDataWithPercentages.map((item, index) => (
                <div
                  key={index}
                  className="h-full group relative"
                  style={{
                    backgroundColor: getChartColor(index),
                    width: `${item.fixed_percentage}%`,
                  }}
                >
                  <div className="absolute bottom-full mb-1 left-1/2 transform -translate-x-1/2 opacity-0 group-hover:opacity-100 transition-opacity bg-background-secondary text-primary text-xs rounded py-1 px-2 pointer-events-none">
                    {formatPercentage(item.fixed_percentage)}
                  </div>
                </div>
              ))}
            </div>
          </div>
        )}

        {!shouldSwapOrder && (
          <div className="mb-6">
            {hasComparison && (
              <div className="flex items-center gap-2 mb-2">
                <span className="text-purple-400 text-sm font-medium">v{mainVersion}</span>
              </div>
            )}
            <div className="flex rounded-md overflow-hidden h-8">
              {dataWithFixedPercentages.map((item, index) => (
                <div
                  key={index}
                  className="h-full group relative"
                  style={{
                    backgroundColor: getChartColor(index),
                    width: `${item.fixed_percentage}%`,
                  }}
                >
                  <div className="absolute bottom-full mb-1 left-1/2 transform -translate-x-1/2 opacity-0 group-hover:opacity-100 transition-opacity bg-background-secondary text-primary text-xs rounded py-1 px-2 pointer-events-none">
                    {formatPercentage(item.fixed_percentage)}
                  </div>
                </div>
              ))}
            </div>
          </div>
        )}

        {/* Legend with both versions' data */}
        <div className="flex-1 overflow-hidden">
          <div className="h-full overflow-y-auto pr-6">
            <div className="">
              {dataWithFixedPercentages.map((item, index) => {
                const comparisonItem = comparisonDataWithPercentages?.find(
                  (c) => c.name === item.name,
                );

                return (
                  <div key={index} className="pb-2">
                    <div className="flex justify-between items-center gap-2">
                      <div
                        className={`flex items-center flex-1 w-[200px] overflow-hidden ${item.onClick ? 'cursor-pointer hover:opacity-80' : ''}`}
                        onClick={() =>
                          item.onClick
                            ? handleFilterTicketsTableFromMetric({
                                ...item.onClick,
                                selected_agent_template_id:
                                  globalTicketFilter.selected_agent_template_id,
                                agent_versions: globalTicketFilter.agent_versions,
                              })
                            : null
                        }
                      >
                        <LegendItem
                          keyName={`${truncateString({ str: item.name, length: 50 })}`}
                          color={getChartColor(index)}
                          className="w-full text-primary dark:text-white hover:text-secondary dark:hover:text-slate-300"
                        />
                      </div>
                      <div className="flex items-center gap-1 whitespace-nowrap">
                        {hasComparison && comparisonItem ? (
                          <>
                            {/* First version (v1) */}
                            {!shouldSwapOrder ? (
                              <>
                                <span className="text-purple-400 text-xs font-medium mr-0.5">
                                  v{comparisonVersion}
                                </span>
                                <span className="text-primary text-sm font-medium text-right w-[50px]">
                                  {formatNumber(comparisonItem.total_count ?? 0)}
                                </span>
                                <div className="min-w-[60px]">
                                  <TrendMetric
                                    value={comparisonItem.percentage_change ?? 0}
                                    trend={
                                      comparisonItem.trend === 'up' ||
                                      comparisonItem.trend === 'down'
                                        ? comparisonItem.trend
                                        : 'constant'
                                    }
                                    className="justify-end"
                                    size={'small'}
                                  />
                                </div>
                              </>
                            ) : (
                              <>
                                <span className="text-purple-400 text-xs font-medium mr-0.5">
                                  v{mainVersion}
                                </span>
                                <span className="text-primary text-sm font-medium text-right w-[50px]">
                                  {formatNumber(item.total_count ?? 0)}
                                </span>
                                <div className="min-w-[60px]">
                                  <TrendMetric
                                    value={item.percentage_change ?? 0}
                                    trend={
                                      item.trend === 'up' || item.trend === 'down'
                                        ? item.trend
                                        : 'constant'
                                    }
                                    className="justify-end"
                                    size={'small'}
                                  />
                                </div>
                              </>
                            )}

                            {/* Divider */}
                            <div className="w-px bg-slate-600/50 h-6 mx-2" />

                            {/* Second version (v1.1) */}
                            {!shouldSwapOrder ? (
                              <>
                                <span className="text-purple-400 text-xs font-medium mr-0.5">
                                  v{mainVersion}
                                </span>
                                <span className="text-primary text-sm font-medium text-right w-[50px]">
                                  {formatNumber(item.total_count ?? 0)}
                                </span>
                                <div className="min-w-[60px]">
                                  <TrendMetric
                                    value={item.percentage_change ?? 0}
                                    trend={
                                      item.trend === 'up' || item.trend === 'down'
                                        ? item.trend
                                        : 'constant'
                                    }
                                    className="justify-end"
                                    size={'small'}
                                  />
                                </div>
                              </>
                            ) : (
                              <>
                                <span className="text-purple-400 text-xs font-medium mr-0.5">
                                  v{comparisonVersion}
                                </span>
                                <span className="text-primary text-sm font-medium text-right w-[50px]">
                                  {formatNumber(comparisonItem.total_count ?? 0)}
                                </span>
                                <div className="min-w-[60px]">
                                  <TrendMetric
                                    value={comparisonItem.percentage_change ?? 0}
                                    trend={
                                      comparisonItem.trend === 'up' ||
                                      comparisonItem.trend === 'down'
                                        ? comparisonItem.trend
                                        : 'constant'
                                    }
                                    className="justify-end"
                                    size={'small'}
                                  />
                                </div>
                              </>
                            )}
                          </>
                        ) : (
                          <>
                            {/* No comparison - just show main data */}
                            <span className="text-primary text-sm font-medium text-right w-[50px]">
                              {formatNumber(item.total_count ?? 0)}
                            </span>
                            <div className="min-w-[60px]">
                              <TrendMetric
                                value={item.percentage_change ?? 0}
                                trend={
                                  item.trend === 'up' || item.trend === 'down'
                                    ? item.trend
                                    : 'constant'
                                }
                                className="justify-end"
                                size={'small'}
                              />
                            </div>
                          </>
                        )}
                      </div>
                    </div>
                  </div>
                );
              })}
            </div>
          </div>
        </div>
      </CardContent>
    </Card>
  );
};
