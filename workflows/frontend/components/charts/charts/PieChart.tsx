import React, { useState, useRef, useEffect } from 'react';
import { PieChart as RechartsPieChart, Pie, Cell, ResponsiveContainer, Tooltip } from 'recharts';
import { Card, CardContent, CardHeader } from '@/components/ui/card';
import { ChartSkeleton } from '@/components/charts/components/ChartSkeleton';
import { NoResults } from '@/components/charts/components/NoResults';
import { ChartHeader } from '../components/ChartHeader';
import { ChartLegend } from '../components/ChartLegend';
import { ChartTooltip } from '../components/ChartTooltip';
import { DateRangeValue } from '@/components/ui/date-range-picker';
import { getChartColor } from '@/lib/charts/colors';
import { useResponsiveWidth } from '@/hooks/sIzes/getResponsiveItemWidth';
import { TrendMetric } from '@/components/metrics/types';
import { ComparisonPieChartData } from '@/types/comparison';

// Define the data structure for pie chart items
export interface PieChartItem {
  name: string;
  value: number;
  percentage?: number;
}

interface PieChartProps {
  data: PieChartItem[];
  header: React.ReactNode;
  isLoading?: boolean;
  height?: number;
  width?: number | string;
  innerRadius?: number;
  outerRadius?: number;
  showPercentage?: boolean;
  showLegend?: boolean;
  toggleOptions?: string[];
  selectedToggle?: string;
  onToggleChange?: (option: string) => void;
  showMore?: {
    showAll: boolean;
    onToggle: (show: boolean) => void;
  };
  tooltipFormatter?: (value: number) => string;
  timeRange?: DateRangeValue;
  tooltipTitle?: (label: string) => string;
  timezone: string;
  onItemClick?: (name: string) => void;
  getItemClassName?: (item: PieChartItem) => string;
  gauge?: boolean;
  gaugeMetric?: TrendMetric;
  comparisonData?: ComparisonPieChartData[];
}

export const PieChart = ({
  data,
  header,
  isLoading = false,
  height = 400,
  innerRadius = 150,
  outerRadius = 200,
  showPercentage = true,
  showLegend = true,
  toggleOptions,
  selectedToggle,
  onToggleChange,
  showMore,
  tooltipFormatter,
  timeRange,
  tooltipTitle,
  timezone,
  onItemClick,
  getItemClassName,
  gauge = false,
  gaugeMetric,
  comparisonData,
}: PieChartProps) => {
  // Existing state
  const [selectedKeys, setSelectedKeys] = React.useState<string[]>(
    data?.map((item) => item.name) || [],
  );

  // Replace the card width measurement code with:
  const { ref: cardRef, width: cardWidth } = useResponsiveWidth();
  const [isReady, setIsReady] = useState(false);

  // Add effect to handle initial render
  useEffect(() => {
    if (cardWidth > 0 && !isReady) {
      setIsReady(true);
    }
  }, [cardWidth, isReady]);

  // Create keys and color mapping for the legend
  const availableKeys = React.useMemo(() => data.map((item) => item.name), [data]);

  const keyColorMap: Record<string, string> = React.useMemo(() => {
    const map: Record<string, string> = {};
    availableKeys.forEach((key, index) => {
      // Find the corresponding data item
      const dataItem = data.find((item) => item.name === key);
      // Use the color from the data item if available, otherwise use the default color
      map[key] = (dataItem as any)?.color || getChartColor(index);
    });
    return map;
  }, [availableKeys, data]);

  // Prepare data for the pie chart
  const pieData = data
    .filter((item) => selectedKeys.includes(item.name))
    .map((item) => ({
      name: item.name,
      value: showPercentage ? item.percentage || 0 : item.value,
      rawValue: item.value,
      percentage: item.percentage || 0,
      color: (item as any)?.color || keyColorMap[item.name],
    }));

  // Update selectedKeys if data changes
  const availableKeysString = React.useMemo(() => availableKeys.join(','), [availableKeys]);

  React.useEffect(() => {
    setSelectedKeys(availableKeys);
  }, [availableKeysString, availableKeys]);

  if (isLoading) {
    return <ChartSkeleton minHeight={height} />;
  }

  if (!data?.length) {
    return <NoResults height={height} />;
  }

  return (
    <Card
      ref={cardRef}
      className="p-4 bg-gradient-to-t from-neutral-400/10 dark:from-slate-500/10 to-transparent backdrop-blur-xl rounded-xl flex flex-col shadow-lg border border-border/30 transition-all duration-100 h-full overflow-x-hidden"
    >
      <CardHeader className="p-2 pb-2 relative">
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
      <CardContent className="relative py-2 px-0 flex-1 overflow-hidden">
        <div className="flex flex-col gap-2 h-full">
          {isReady &&
            (() => {
              // Use the height prop to maintain responsiveness with grid layout
              const containerHeight = height;

              return (
                <div className="w-full" style={{ height: containerHeight }}>
                  <ResponsiveContainer width="100%" height="100%">
                    <RechartsPieChart>
                      {/* Render comparison data first so it sits underneath current data */}
                      {comparisonData &&
                        comparisonData.length > 0 &&
                        comparisonData[0]?.chart_data && (
                          <Pie
                            data={comparisonData[0].chart_data.map((item: any) => ({
                              name: String(item.label),
                              value: Number(item.value_percentage) || 0,
                              rawValue: Number(item.value) || 0,
                              percentage: Number(item.value_percentage) || 0,
                              color: item.color || getChartColor(0),
                            }))}
                            cx="50%"
                            cy={gauge ? '90%' : '50%'}
                            labelLine={false}
                            outerRadius={gauge ? '120%' : '90%'}
                            innerRadius={gauge ? '80%' : '60%'}
                            fill="#8884d8"
                            dataKey="value"
                            paddingAngle={2}
                            startAngle={gauge ? 180 : 90}
                            endAngle={gauge ? 0 : -270}
                            isAnimationActive={false}
                            className="outline-none"
                          >
                            {comparisonData[0].chart_data.map((item: any, index: number) => (
                              <Cell
                                key={`comparison-cell-${item.label}`}
                                fill={item.color || getChartColor(index)}
                                stroke="transparent"
                                className="outline-none"
                                style={{
                                  opacity: gauge ? 0.35 : 0.25, // lighter opacity
                                }}
                              />
                            ))}
                          </Pie>
                        )}

                      {/* Now render the current data as a thin ring on top */}
                      <Pie
                        data={pieData}
                        cx="50%"
                        cy={gauge ? '90%' : '50%'}
                        labelLine={false}
                        outerRadius={gauge ? '120%' : '90%'}
                        innerRadius={
                          comparisonData &&
                          comparisonData.length > 0 &&
                          comparisonData[0]?.chart_data
                            ? gauge
                              ? '105%'
                              : '75%' // Thin ring when comparison data exists
                            : gauge
                              ? '80%'
                              : '60%' // Original full size when no comparison data
                        }
                        fill="#8884d8"
                        dataKey="value"
                        paddingAngle={2}
                        startAngle={gauge ? 180 : 90}
                        endAngle={gauge ? 0 : -270}
                        isAnimationActive={false}
                        onClick={(entry) => onItemClick && onItemClick(entry.name)}
                        className="outline-none focus:outline-none"
                      >
                        {pieData.map((entry) => (
                          <Cell
                            key={`cell-${entry.name}`}
                            fill={entry.color || keyColorMap[entry.name]}
                            stroke="transparent"
                            className={`outline-none focus:outline-none active:outline-none ${
                              getItemClassName
                                ? getItemClassName(entry)
                                : onItemClick
                                  ? 'cursor-pointer'
                                  : ''
                            }`}
                          />
                        ))}
                      </Pie>
                      {gauge && gaugeMetric && (
                        <g>
                          <text
                            x={cardWidth / 2 - 15}
                            y={containerHeight - 100}
                            textAnchor="middle"
                            style={{
                              fontSize: '4rem',
                              fontWeight: 'bold',
                              fill: 'rgb(255, 255, 255)',
                              fontFamily: 'inherit',
                            }}
                          >
                            {typeof gaugeMetric.value === 'string'
                              ? gaugeMetric.value
                              : gaugeMetric.unit === 'percentage'
                                ? `${Math.round(gaugeMetric.value)}%`
                                : gaugeMetric.value}
                          </text>
                          <text
                            x={cardWidth / 2 - 18}
                            y={containerHeight - 76}
                            textAnchor="middle"
                            style={{
                              fontSize: '0.875rem',
                              fill: 'rgb(203, 213, 225)',
                              fontFamily: 'inherit',
                            }}
                          >
                            {gaugeMetric.label}
                          </text>
                        </g>
                      )}
                      <Tooltip
                        content={({ payload }) => {
                          if (!payload || payload.length === 0) return null;

                          // Transform the payload to include color information and comparison data
                          const formattedPayload = payload.map((entry) => {
                            const baseEntry = {
                              ...entry,
                              color: entry.payload.color,
                              name: entry.name,
                              value: entry.value,
                              dataKey: entry.dataKey,
                            };

                            // If we have comparison data, find the matching comparison value
                            if (
                              comparisonData &&
                              comparisonData.length > 0 &&
                              comparisonData[0]?.chart_data
                            ) {
                              const comparisonItem = comparisonData[0].chart_data.find(
                                (item: any) => String(item.label) === entry.name,
                              );
                              if (comparisonItem) {
                                // Get version from the first metric's versions array
                                const version =
                                  comparisonData[0].metrics?.[0]?.versions?.[0] || 'N/A';
                                return {
                                  ...baseEntry,
                                  comparisonValue: comparisonItem.value_percentage,
                                  version: version,
                                };
                              }
                            }

                            return baseEntry;
                          });

                          return (
                            <ChartTooltip
                              payload={formattedPayload}
                              timeRange={timeRange}
                              valueFormatter={(value) =>
                                showPercentage
                                  ? `${Number(value).toFixed(1)}%`
                                  : tooltipFormatter
                                    ? tooltipFormatter(value)
                                    : value.toString()
                              }
                              selectedKeys={selectedKeys}
                              tooltipTitle={tooltipTitle}
                              timezone={timezone}
                            />
                          );
                        }}
                        cursor={{ fill: 'transparent' }}
                      />
                    </RechartsPieChart>
                  </ResponsiveContainer>
                </div>
              );
            })()}

          {showLegend && (
            <div className="w-full flex justify-center px-4">
              <ChartLegend
                keys={availableKeys}
                colors={availableKeys.map((key: string) => keyColorMap[key])}
                selectedKeys={selectedKeys}
                onLegendClick={(key: string) => {
                  // If onItemClick is provided, use it when a legend item is clicked
                  if (onItemClick) {
                    onItemClick(key);
                    return;
                  }

                  setSelectedKeys((prev: string[]) =>
                    prev.includes(key) ? prev.filter((k: string) => k !== key) : [...prev, key],
                  );
                }}
                className="px-0 max-w-[100%]"
                containerWidth={cardWidth * 0.9}
              />
            </div>
          )}
        </div>
      </CardContent>
    </Card>
  );
};
