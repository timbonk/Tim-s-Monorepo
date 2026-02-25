import { Card, CardContent, CardHeader } from '@/components/ui/card';
import React, { useState, useMemo, useEffect } from 'react';
import {
  AreaChart,
  CartesianGrid,
  XAxis,
  YAxis,
  ResponsiveContainer,
  Tooltip,
  Area,
} from 'recharts';
import { formatNumber } from '@/app/utils/numbers';
import { ChartSkeleton } from '@/components/charts/components/ChartSkeleton';
import { NoResults } from '@/components/charts/components/NoResults';
import { DateRangeValue } from '@/components/ui/date-range-picker';
import { getChartTooltipDate } from '@/lib/charts/getChartTooltipDate';
import { ChartTooltip } from '../components/ChartTooltip';
import { ChartHeader } from '../components/ChartHeader';
import { getChartColor } from '@/lib/charts/colors';
import { ChartLegend } from '../components/ChartLegend';
import { stringToSentenceCase } from '@/lib/strings/stringToSentenceCase';
import { formatPercentage } from '@/app/utils/numbers/formatPercentage';
import { SeriesItems } from '@/app/utils/charts';
import { useResponsiveWidth } from '@/hooks/sIzes/getResponsiveItemWidth';

export interface MultiLineChartProps {
  id: string;
  series: SeriesItems[];
  header: React.ReactNode;
  subheader?: string;
  isLoading?: boolean;
  timeRange?: DateRangeValue;
  timeRangeStart?: number;
  timeRangeEnd?: number;
  height?: number;
  width?: number;
  valueLabel?: string;
  maxDomain?: number;
  minDomain?: number;
  xAxisProps?: {
    angle?: number;
    dy?: number;
    height?: number;
  };
  toggleOptions?: string[];
  selectedToggle?: string;
  onToggleChange?: (option: string) => void;
  showMore?: {
    showAll: boolean;
    onToggle: (show: boolean) => void;
  };
  yAxisWidth?: number;
  tooltipTitle?: (label: string) => string;
  valueFormatter?: (value: number) => string;
  showFilter?: boolean;
  isShowLegend?: boolean;
  percentage?: boolean;
  valueKey?: {
    name: string;
    formatter?: (value: any) => string;
  };
  timezone: string;
  onLineClick?: (seriesName: string) => void;
  comparisonSeries?: SeriesItems[];
  comparisonVersion?: string;
  mainVersion?: string;
}

export const MultiLineChart = ({
  id,
  series,
  header,
  subheader,
  isLoading,
  timeRange,
  timeRangeStart,
  timeRangeEnd,
  height,
  valueLabel,
  maxDomain,
  minDomain,
  xAxisProps,
  toggleOptions,
  selectedToggle,
  onToggleChange,
  showMore,
  yAxisWidth = 60,
  tooltipTitle,
  valueFormatter,
  isShowLegend = true,
  percentage = false,
  valueKey,
  timezone,
  onLineClick,
  comparisonSeries,
  comparisonVersion,
  mainVersion,
}: MultiLineChartProps) => {
  // Transform series data into the format expected by Recharts
  const chartData = useMemo(() => {
    if (!series?.length) return [];

    // Get all unique timestamps across all series (including comparison)
    const allTimestamps = new Set<number>();
    series.forEach((seriesItem) => {
      seriesItem.data.forEach((point) => {
        allTimestamps.add(point.timestamp);
      });
    });

    // Add timestamps from comparison series
    if (comparisonSeries?.length) {
      comparisonSeries.forEach((seriesItem) => {
        seriesItem.data.forEach((point) => {
          allTimestamps.add(point.timestamp);
        });
      });
    }

    // Sort timestamps chronologically
    const sortedTimestamps = Array.from(allTimestamps).sort((a, b) => a - b);

    // Create a map for each series for quick lookup
    const seriesMaps = series.map((seriesItem) => {
      const dataMap = new Map<number, number | string>();
      seriesItem.data.forEach((point) => {
        dataMap.set(point.timestamp, point.value);
      });
      return {
        name: seriesItem.name,
        dataMap,
      };
    });

    // Create a map for each comparison series
    const comparisonSeriesMaps = (comparisonSeries || []).map((seriesItem) => {
      const dataMap = new Map<number, number | string>();
      seriesItem.data.forEach((point) => {
        dataMap.set(point.timestamp, point.value);
      });
      return {
        name: `comparison-${seriesItem.name}`,
        dataMap,
      };
    });

    // Create the combined data points
    return sortedTimestamps.map((timestamp) => {
      const dataPoint: Record<string, any> = {
        timestamp,
        name: new Date(timestamp).toISOString(), // Used for x-axis display
      };

      // Add values from each main series
      seriesMaps.forEach(({ name, dataMap }) => {
        dataPoint[name] = dataMap.get(timestamp) ?? null;
      });

      // Add values from each comparison series
      comparisonSeriesMaps.forEach(({ name, dataMap }) => {
        dataPoint[name] = dataMap.get(timestamp) ?? null;
      });

      return dataPoint;
    });
  }, [series, comparisonSeries]);

  // Get available keys for the legend (main series only, not comparison)
  const availableKeys = useMemo(() => {
    return series.map((item) => item.name);
  }, [series]);

  // Get comparison keys
  const comparisonKeys = useMemo(() => {
    if (!comparisonSeries?.length) return [];
    return comparisonSeries.map((item) => `comparison-${item.name}`);
  }, [comparisonSeries]);

  // Initialize selectedKeys with all availableKeys
  const [selectedKeys, setSelectedKeys] = useState<string[]>(() => availableKeys);

  // Update selectedKeys when availableKeys changes
  useEffect(() => {
    setSelectedKeys(availableKeys);
  }, [availableKeys]);

  const [activeHoverItem, setActiveHoverItem] = useState<string | null>(null);

  // Calculate key color map for consistent colors (for both main and comparison series)
  const keyColorMap = useMemo(() => {
    const colorMap: Record<string, string> = {};

    // Main series colors
    availableKeys.forEach((key, index) => {
      colorMap[key] = getChartColor(index);
    });

    // Comparison series use same colors as their main counterparts
    comparisonKeys.forEach((key) => {
      const mainKey = key.replace('comparison-', '');
      const mainIndex = availableKeys.indexOf(mainKey);
      colorMap[key] = mainIndex >= 0 ? getChartColor(mainIndex) : getChartColor(0);
    });

    return colorMap;
  }, [availableKeys, comparisonKeys]);

  const shouldRotateLabels = useMemo(() => {
    return chartData.length > 20;
  }, [chartData.length]);

  // Replace the card width measurement code with:
  const { ref: cardRef, width: cardWidth } = useResponsiveWidth();

  if (isLoading) {
    return <ChartSkeleton minHeight={height} />;
  }

  if (!chartData?.length) return <NoResults height={height} />;

  return (
    <Card
      ref={cardRef}
      className="p-4 bg-gradient-to-t from-neutral-400/10 dark:from-slate-500/10 to-transparent backdrop-blur-xl rounded-xl flex flex-col justify-between shadow-lg border border-border/30 transition-all duration-100 h-full overflow-hidden"
    >
      <CardHeader className="p-2 relative overflow-x-hidden">
        <div className="w-full flex justify-between items-start">
          <div className="flex-1">
            <div className="w-full">
              <ChartHeader
                title={header}
                toggleOptions={toggleOptions}
                selectedToggle={selectedToggle}
                onToggleChange={onToggleChange}
                showMore={showMore}
              />
            </div>
          </div>
        </div>
      </CardHeader>
      <CardContent className="relative py-4 flex-grow flex flex-col justify-between">
        <ResponsiveContainer width="100%" height={height}>
          <AreaChart
            data={chartData}
            margin={{
              top: 24,
              right: 10,
              left: 0,
              bottom: 10,
            }}
            onMouseMove={(state) => {
              if (state?.activePayload?.[0]) {
                setActiveHoverItem(state.activePayload[0].payload.name.toString());
              }
            }}
            onMouseLeave={() => {
              setActiveHoverItem(null);
            }}
          >
            <CartesianGrid
              strokeDasharray="3 3"
              vertical={false}
              horizontal={true}
              stroke="rgba(255,255,255,0.1)"
            />
            <XAxis
              dataKey="timestamp"
              type="number"
              scale="time"
              domain={['dataMin', 'dataMax']}
              axisLine={false}
              tickLine={false}
              tick={(props) => {
                const { x, y, payload } = props;
                // Calculate dynamic font size based on number of ticks
                const baseFontSize = 12;
                const minFontSize = 10;
                const tickCount = chartData.length;
                const dynamicFontSize = Math.max(
                  minFontSize,
                  Math.min(baseFontSize, baseFontSize * (20 / tickCount)),
                );

                return (
                  <g transform={`translate(${x},${y})`}>
                    <text
                      x={0}
                      y={0}
                      dy={12}
                      textAnchor={'end'}
                      fill="#9ca3af"
                      fontSize={dynamicFontSize}
                      fontWeight={400}
                      transform={'rotate(-45)'}
                    >
                      {getChartTooltipDate({
                        timestamp: payload.value,
                        timezone: timezone,
                        timeRange: timeRange,
                        timeRangeStart: timeRangeStart,
                        timeRangeEnd: timeRangeEnd,
                      })}
                    </text>
                  </g>
                );
              }}
              height={60}
              interval={0}
            />
            <YAxis
              axisLine={false}
              tickLine={false}
              width={yAxisWidth}
              domain={[
                minDomain !== undefined ? minDomain : 'auto',
                maxDomain !== undefined ? maxDomain : 'auto',
              ]}
              padding={{ bottom: 0 }}
              tick={{
                fill: '#9ca3af',
                fontSize: 12,
                fontWeight: 400,
              }}
              tickFormatter={(value) => {
                if (percentage) {
                  return formatPercentage(value);
                }
                return valueFormatter
                  ? valueFormatter(value)
                  : formatNumber(value, { compact: true });
              }}
            />
            <Tooltip
              content={({ payload, label }) => {
                if (!payload || !payload.length) return null;

                // Filter out items with values less than 1 second
                let filteredPayload = payload.filter((item) => {
                  // Skip filtering if no valueKey formatter
                  if (!valueKey?.formatter) return true;

                  const value = item.value as number;
                  // Keep items where value is >= 1 or not in seconds
                  return value >= 1 || !valueKey.formatter(value).includes('sec');
                });

                // If all items were filtered out, don't show tooltip
                if (filteredPayload.length === 0) return null;

                // Merge main and comparison data for side-by-side display
                if (comparisonSeries && comparisonSeries.length > 0 && comparisonVersion) {
                  const mergedPayload: any[] = [];

                  // Group by series name
                  availableKeys.forEach((key) => {
                    const mainItem = filteredPayload.find(
                      (item) => item.name === stringToSentenceCase(key),
                    );
                    const comparisonKey = `comparison-${key}`;
                    const comparisonItem = filteredPayload.find(
                      (item) => item.dataKey === comparisonKey,
                    );

                    if (mainItem) {
                      // Add comparison data to main item if it exists
                      mergedPayload.push({
                        ...mainItem,
                        comparisonValue: comparisonItem?.value,
                        version: comparisonVersion,
                        mainVersion: mainVersion,
                      });
                    }
                  });

                  filteredPayload = mergedPayload.length > 0 ? mergedPayload : filteredPayload;
                }

                return (
                  <div className="relative z-[9999]">
                    <ChartTooltip
                      payload={filteredPayload}
                      label={label}
                      timeRange={timeRange}
                      timeRangeStart={timeRangeStart}
                      timeRangeEnd={timeRangeEnd}
                      selectedKeys={selectedKeys}
                      tooltipTitle={tooltipTitle}
                      timezone={timezone}
                      valueFormatter={(value) => {
                        // Always use the valueKey formatter if provided
                        if (valueKey?.formatter) {
                          return valueKey.formatter(value);
                        }

                        // Otherwise use the default formatter
                        return percentage
                          ? formatPercentage(value)
                          : formatNumber(value, {
                              compact: false,
                            });
                      }}
                    />
                  </div>
                );
              }}
              wrapperStyle={{ zIndex: 9999 }}
              cursor={{
                stroke: 'var(--border)',
                strokeWidth: 1,
                strokeDasharray: '4 4',
                fill: 'transparent',
              }}
            />
            {/* Render comparison data first so it sits underneath current data */}
            {comparisonKeys.map((key) => (
              <Area
                key={key}
                type="linear"
                dataKey={key}
                name={`Comparison - ${stringToSentenceCase(key.replace('comparison-', ''))}`}
                stroke={keyColorMap[key]}
                fill={keyColorMap[key]}
                fillOpacity={0.1}
                strokeWidth={2}
                strokeDasharray="5 5"
                dot={false}
                activeDot={false}
                isAnimationActive={false}
                stackId={`comparison-${key}`}
              />
            ))}
            {/* Now render the current data on top */}
            {selectedKeys.map((key) => (
              <Area
                key={key}
                type="linear"
                dataKey={key}
                name={stringToSentenceCase(key)}
                stroke={keyColorMap[key]}
                fill={keyColorMap[key]}
                fillOpacity={0.2}
                strokeWidth={2}
                dot={false}
                activeDot={{
                  r: 4,
                  fill: keyColorMap[key],
                  stroke: keyColorMap[key],
                  strokeWidth: 2,
                  cursor: 'pointer',
                  onClick: (event) => {
                    if (onLineClick) onLineClick(key);
                  },
                }}
                isAnimationActive={false}
                stackId={key}
              />
            ))}
          </AreaChart>
        </ResponsiveContainer>

        {isShowLegend && (
          <div className="w-full flex justify-center mt-1 mb-2">
            <ChartLegend
              keys={availableKeys}
              colors={availableKeys.map((key) => keyColorMap[key])}
              selectedKeys={selectedKeys}
              onLegendClick={(key) => {
                // If onLineClick is provided, use it when a legend item is clicked
                if (onLineClick) {
                  onLineClick(key);
                  return;
                }

                // Default behavior for toggling visibility
                setSelectedKeys((prev) =>
                  prev.includes(key) ? prev.filter((k) => k !== key) : [...prev, key],
                );
              }}
              containerWidth={cardWidth * 0.9}
            />
          </div>
        )}
      </CardContent>
    </Card>
  );
};
