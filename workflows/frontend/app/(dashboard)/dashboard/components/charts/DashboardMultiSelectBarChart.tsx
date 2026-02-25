import React, { useMemo } from 'react';
import { MultiSelectStackedBarChart } from '@/components/charts/charts/MultiSelectStackedBarChart';
import { BarChartYAxisType, ColumnBarChartData, ChartOnClickParams } from '@/app/utils/charts';
import { ChartHeader } from '@/components/charts/components/ChartHeader';
import { convertDashboardToTrendMetric } from '@/lib/dashboard/metrics';
import { DEFAULT_TIMEZONE } from '@/utils/constants';
import { useAtomValue } from 'jotai';
import { globalTicketFilterAtom } from '@/jotai/dashboard';
import type { GlobalTicketFilter } from '../../types';
import { makeFilteredLabel } from '../../constants';
import { ComparisonBarChartData, LegendClickData, BarClickData } from '@/types/comparison';

interface DashboardMultiSelectBarChartProps {
  chart: ColumnBarChartData;
  title: string;
  isLoading?: boolean;
  isShowLegend?: boolean;
  isHorizontal?: boolean;
  height?: number;
  comparisonData?: ComparisonBarChartData[];
  onLegendClick?: (clickData: LegendClickData) => void;
  onBarClick?: (clickData: BarClickData) => void;
  collapseLegendOnExhaustion?: boolean;
  isIntentsDrilldown?: boolean;
}

export const DashboardMultiSelectBarChart: React.FC<DashboardMultiSelectBarChartProps> = ({
  chart,
  title,
  isLoading,
  isShowLegend,
  isHorizontal = false,
  height,
  comparisonData,
  onLegendClick,
  onBarClick,
  collapseLegendOnExhaustion,
  isIntentsDrilldown,
}) => {
  const globalFilter = useAtomValue(globalTicketFilterAtom);

  const transformedData = useMemo(() => {
    if (!chart?.chart_data) return [];

    if (isHorizontal) {
      // Horizontal (bar) chart transformation
      return chart.chart_data.map((series) => {
        const itemName = (series.label || series.name || 'Unknown Category') as string;
        const transformedItem: {
          name: string;
          _totalWeightedRate?: number;
          _total?: number;
          [key: string]:
            | string
            | number
            | {
                value: number;
                tooltipValue?: number;
                on_click?: ChartOnClickParams;
                color?: string;
                id?: string;
              }
            | undefined;
        } = { name: itemName };

        if (typeof (series as any).rate === 'number') {
          transformedItem._totalWeightedRate = (series as any).rate;
        }
        if (typeof series.value === 'number') {
          transformedItem._total = series.value;
        }

        series.data.forEach((dp) => {
          const segmentKey = (
            typeof dp.label === 'number' ? dp.label.toString() : dp.label
          ) as string;
          transformedItem[segmentKey] = {
            id: segmentKey,
            value: dp.value,
            tooltipValue: dp.value,
            ...(dp.on_click && { on_click: dp.on_click }),
            ...(dp.color && { color: dp.color }),
          };
        });
        return transformedItem;
      });
    } else {
      const dataMap = new Map<
        string,
        {
          name: string;
          [key: string]: number | string | ChartOnClickParams | undefined;
        }
      >();
      chart.chart_data.forEach((series) => {
        const seriesName = series.name;
        if (!seriesName) return;

        series.data.forEach((dp) => {
          const categoryName = (
            typeof dp.label === 'number' ? dp.label.toString() : dp.label
          ) as string;
          if (!dataMap.has(categoryName)) {
            dataMap.set(categoryName, { name: categoryName });
          }
          const entry = dataMap.get(categoryName)!;
          entry[seriesName] = dp.value;
          entry[`${seriesName}_on_click`] = dp.on_click;
        });
      });
      return Array.from(dataMap.values());
    }
  }, [chart?.chart_data, isHorizontal]);

  const availableKeys = useMemo(() => {
    if (!chart?.chart_data) return [];
    const keys = new Set<string>();

    if (isHorizontal) {
      chart.chart_data.forEach((series) => {
        series.data.forEach((dp) => {
          keys.add((typeof dp.label === 'number' ? dp.label.toString() : dp.label) as string);
        });
      });
    } else {
      // Only include series keys that have at least one non-zero value after filters
      chart.chart_data.forEach((series) => {
        if (!series.name) return;
        const hasAny = series.data?.some((dp) => (dp?.value ?? 0) > 0);
        if (hasAny) keys.add(series.name);
      });
      // Fallback: if everything was filtered to zero but we still have series, include their names
      if (keys.size === 0) {
        chart.chart_data.forEach((series) => {
          if (series.name) keys.add(series.name);
        });
      }
      // Hide subintents that are already selected (only for Intents Drill Down column charts)
      if (isIntentsDrilldown) {
        const selectedSubs = (globalFilter as GlobalTicketFilter).sub_intents ?? [];
        if (selectedSubs.length) {
          const filtered = Array.from(keys).filter((k) => !selectedSubs.includes(k));
          return filtered;
        }
      }

      // Add comparison data keys for vertical charts
      if (comparisonData && !isHorizontal) {
        comparisonData.forEach((comparisonChart) => {
          if (comparisonChart.chart_data) {
            comparisonChart.chart_data.forEach((series) => {
              if (series.name) keys.add(series.name);
            });
          }
        });
      }
    }
    return Array.from(keys);
  }, [chart?.chart_data, isHorizontal, comparisonData, isIntentsDrilldown, globalFilter]);

  // When drilling into subintents, if there are no remaining options (all keys are selected sub_intents),
  // collapse the legend to a single combined label for clarity
  const shouldCollapseLegend = useMemo(() => {
    const selectedSubs = globalFilter?.sub_intents;
    if (!collapseLegendOnExhaustion || isHorizontal) return false;
    if (!selectedSubs || selectedSubs.length === 0) return false;
    if (availableKeys.length === 0) return true; // nothing remaining
    return availableKeys.every((k) => selectedSubs.includes(k));
  }, [collapseLegendOnExhaustion, isHorizontal, availableKeys, globalFilter]);

  const collapsedLegendLabel = useMemo(() => {
    const parts: string[] = [];
    const intents = globalFilter?.intents;
    const subs = globalFilter?.sub_intents;
    if (intents?.length) parts.push(...intents);
    if (subs?.length) parts.push(...subs);
    return makeFilteredLabel(parts);
  }, [globalFilter]);

  // Create legend items with their on_click handlers
  const legendItems = useMemo(() => {
    if (!chart?.chart_data) return [];

    if (isHorizontal) {
      // For horizontal charts, get on_click from all series data
      const legendItems = new Map<string, { key: string; on_click?: ChartOnClickParams }>();

      chart.chart_data.forEach((series) => {
        series.data.forEach((dp) => {
          const key = (typeof dp.label === 'number' ? dp.label.toString() : dp.label) as string;
          // Only add if we don't already have this key or if the current item has an on_click
          if (!legendItems.has(key) || dp.on_click) {
            const on_click = dp.on_click ? { ...dp.on_click } : undefined;
            if (on_click?.time_range) {
              delete on_click.time_range;
            }
            legendItems.set(key, {
              key,
              on_click,
            });
          }
        });
      });

      return Array.from(legendItems.values());
    } else {
      // For vertical charts, find the first datapoint with on_click; otherwise synthesize from series name
      const legendItems: Array<{ key: string; on_click?: ChartOnClickParams }> = chart.chart_data
        .filter((series) => series.name)
        .map((series) => {
          const dpWithOnClick = series.data.find((dp) => !!dp.on_click);
          let on_click: ChartOnClickParams | undefined = dpWithOnClick?.on_click
            ? { ...dpWithOnClick.on_click }
            : { intents: [series.name!] };
          // Drop any nested time_range from datapoints to avoid type mismatch
          if (on_click && typeof on_click === 'object' && 'time_range' in on_click) {
            delete on_click.time_range;
          }
          return {
            key: series.name!,
            on_click,
          };
        });

      // Add comparison data legend items for vertical charts
      if (comparisonData && !isHorizontal) {
        comparisonData.forEach((comparisonChart) => {
          if (comparisonChart.chart_data) {
            comparisonChart.chart_data.forEach((series) => {
              if (series.name) {
                const on_click = series.data[0]?.on_click
                  ? { ...series.data[0].on_click }
                  : undefined;
                if (on_click?.time_range) {
                  delete on_click.time_range;
                }
                legendItems.push({
                  key: series.name,
                  ...(on_click && { on_click }),
                });
              }
            });
          }
        });
      }

      return legendItems;
    }
  }, [chart?.chart_data, isHorizontal, comparisonData]);

  // Convert metrics to TrendMetric format with version labels
  const trendMetrics = useMemo(() => {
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

  // Extract versions for tooltip
  const mainVersion = useMemo(() => {
    const version = chart?.metrics?.[0]?.versions?.[0];
    return version === null ? 'Draft' : version?.toString();
  }, [chart?.metrics]);

  const comparisonVersion = useMemo(() => {
    const version = comparisonData?.[0]?.metrics?.[0]?.versions?.[0];
    return version === null ? 'Draft' : version?.toString();
  }, [comparisonData]);

  return (
    <MultiSelectStackedBarChart
      id={`dashboard-multiselect-${isHorizontal ? 'bar' : 'column'}-${title.toLowerCase().replace(/\s+/g, '-')}`}
      header={<ChartHeader title={title} metrics={trendMetrics} />}
      percentage={chart.y_axis === BarChartYAxisType.PERCENTAGE}
      height={(height ?? 350) + ((chart?.metrics?.length ?? 0) > 0 ? 0 : 68)}
      data={transformedData}
      comparisonData={comparisonData}
      mainVersion={mainVersion}
      comparisonVersion={comparisonVersion}
      timezone={chart.timezone || DEFAULT_TIMEZONE}
      timeRangeStart={globalFilter.time_range.start_time}
      timeRangeEnd={globalFilter.time_range.end_time}
      isLoading={isLoading}
      availableKeys={availableKeys}
      isHorizontal={isHorizontal}
      isShowLegend={shouldCollapseLegend ? false : isShowLegend}
      collapsedLegendLabel={shouldCollapseLegend ? collapsedLegendLabel : undefined}
      timeRange={globalFilter?.time_range?.lookback}
      legendItems={legendItems}
      onLegendItemClick={onLegendClick}
      onBarClick={onBarClick}
    />
  );
};
