import { Card, CardContent, CardHeader } from '@/components/ui/card';
import React, { useState, useMemo, useRef, useEffect } from 'react';
import { Bar, BarChart, CartesianGrid, XAxis, YAxis, ResponsiveContainer, Tooltip } from 'recharts';
import { formatNumber } from '@/app/utils/numbers';
import { ChartSkeleton } from '@/components/charts/components/ChartSkeleton';
import { NoResults } from '@/components/charts/components/NoResults';
import { DateRangeValue } from '@/components/ui/date-range-picker';
import { getChartTooltipDate } from '@/lib/charts/getChartTooltipDate';
import { ChartTooltip } from '../components/ChartTooltip';
import { ChartHeader } from '../components/ChartHeader';
import { getChartColor } from '@/lib/charts/colors';
import { ChartLegend } from '../components/ChartLegend';
import { renderFloatingBarLabel } from '@/components/charts/components/FloatingBarLabel';
import { RoundedStackCell } from '../components/RoundedStackCell';
import { formatPercentage } from '@/app/utils/numbers/formatPercentage';
import { ShapeProps, ValueItem } from '../types';
import { stringToSentenceCase } from '@/lib/strings/stringToSentenceCase';
import { useResponsiveWidth } from '@/hooks/sIzes/getResponsiveItemWidth';
import { truncateString } from '@/lib/strings/truncateString';
import { useTickets } from '@/app/(dashboard)/tickets/hooks/useTicketsTable';
import { wrapTextToArray } from '@/lib/strings/wrapText';
import { globalTicketFilterAtom } from '@/jotai/dashboard';
import { useAtomValue } from 'jotai';
import { ComparisonBarChartData } from '@/types/comparison';
import { ChartOnClickParams } from '@/app/utils/charts';
import { LegendClickData } from '@/types/comparison';

export interface BarChartProps {
  data: Array<{
    name: string;
    _total?: number;
    _totalPercentage?: number;
    _totalWeightedRate?: number;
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
      | ChartOnClickParams
      | undefined;
  }>;
  comparisonData?: ComparisonBarChartData[];
  header: React.ReactNode;
  subheader?: string;
  valueLabel?: string;
  maxDomain?: number;
  xAxisProps?: {
    angle?: number;
    dy?: number;
    height?: number;
    interval?: number;
  };
  isLoading?: boolean;
  timeRange?: DateRangeValue;
  timeRangeStart?: number;
  timeRangeEnd?: number;
  isHorizontal?: boolean;
  availableKeys?: string[];
  toggleOptions?: string[];
  selectedToggle?: string;
  onToggleChange?: (option: string) => void;
  onBarClick?: (data: any) => void; // Recharts CategoricalChartState type
  barSize?: number;
  minBarSize?: number;
  valueKey?: {
    name: string;
    formatter?: (value: number) => string;
    itemSuffix?: string;
  };
  maxXAxisDomain?: number;
  percentage?: boolean;
  isShowLegend?: boolean;
  // Optional collapsed legend label when collapsing
  collapsedLegendLabel?: string;
  showMore?: {
    showAll: boolean;
    onToggle: (show: boolean) => void;
  };
  tooltipTitle?: (label: string) => string;
  customColorMap?: Record<string, string>;
  timezone: string;
  onLegendItemClick?: (clickData: LegendClickData) => void;
}

interface MultiSelectStackedBarChartProps extends BarChartProps {
  id: string;
  height?: number;
  width?: number;
  showFilter?: boolean;
  yAxisWidth?: number;
  legendItems?: Array<{ key: string; on_click?: ChartOnClickParams }>;
  mainVersion?: string;
  comparisonVersion?: string;
}

// Helper to measure text width in pixels
const getTextWidth = (text: string, font = '12px Inter, sans-serif') => {
  if (typeof window === 'undefined') return 60;
  const canvas = document.createElement('canvas');
  const context = canvas.getContext('2d');
  if (!context) return 60;
  context.font = font;
  return context.measureText(text).width;
};

export const MultiSelectStackedBarChart = ({
  isLoading,
  data,
  comparisonData,
  header,
  maxDomain,
  height = 350,
  xAxisProps,
  timeRange,
  timeRangeStart,
  timeRangeEnd,
  isHorizontal = false,
  availableKeys: propAvailableKeys,
  toggleOptions,
  selectedToggle,
  onToggleChange,
  onBarClick,
  valueKey,
  percentage = false,
  isShowLegend = true,
  collapsedLegendLabel,
  showMore,
  tooltipTitle,
  customColorMap,
  timezone,
  onLegendItemClick,
  legendItems,
  mainVersion,
  comparisonVersion,
}: MultiSelectStackedBarChartProps) => {
  const { handleFilterTicketsTableFromMetric } = useTickets();
  const globalTicketFilter = useAtomValue(globalTicketFilterAtom);
  const { ref: cardRef, width: cardWidth } = useResponsiveWidth();

  const availableKeys = useMemo(() => {
    if (propAvailableKeys && propAvailableKeys.length > 0) return propAvailableKeys;

    // Get all unique keys from all data items that have non-zero values
    const keysWithData = new Set<string>();
    data.forEach((item) => {
      Object.entries(item)
        .filter(([key, value]) => {
          // Only include keys that aren't metadata and have actual values
          return (
            key !== 'name' &&
            !key.startsWith('_') &&
            value !== undefined &&
            value !== null &&
            // Handle both direct values and object values with a 'value' property
            ((typeof value === 'object' &&
              value !== null &&
              'value' in value &&
              value.value !== 0) ||
              (typeof value === 'number' && value !== 0))
          );
        })
        .forEach(([key]) => keysWithData.add(key));
    });

    return Array.from(keysWithData);
  }, [data, propAvailableKeys]);

  // Initialize selectedKeys with all availableKeys
  const [selectedKeys, setSelectedKeys] = useState<string[]>(() => availableKeys);

  // Update selectedKeys when availableKeys changes
  useEffect(() => {
    setSelectedKeys(availableKeys);
  }, [availableKeys]);

  // Guard: if selectedKeys ever becomes empty while keys are available, restore selection
  useEffect(() => {
    if (availableKeys.length > 0 && selectedKeys.length === 0) {
      setSelectedKeys(availableKeys);
    }
  }, [availableKeys, selectedKeys]);

  const [activeHoverBar, setActiveHoverBar] = useState<string | null>(null);
  const [visibleLegendCount, setVisibleLegendCount] = useState<number>(8);
  const legendContainerRef = useRef<HTMLDivElement>(null);

  // Add function to calculate optimal Y-axis width
  const calculateYAxisWidth = useMemo(() => {
    if (!data?.length) return 30; // Default width

    if (isHorizontal) {
      // Account for wrapped labels (15 chars per line)
      const getMaxLineWidth = (label: string) => {
        const lines = [];
        for (let i = 0; i < label.length; i += 15) {
          lines.push(label.slice(i, i + 15));
        }
        return Math.max(...lines.map((line) => getTextWidth(line)));
      };
      const maxWidth = Math.max(...data.map((item) => getMaxLineWidth(item.name || '')));
      // Use a larger padding for safety
      return Math.min(Math.max(maxWidth + 16, 64), 104);
    } else {
      // For vertical, measure the widest Y tick label
      // Find all Y tick values (min, max, and some in between)
      const values = data.flatMap((item) => {
        return Object.values(item)
          .filter((v) => typeof v === 'number')
          .map((v) => v as number);
      });
      const min = Math.min(0, ...values);
      const max = Math.max(0, ...values);
      // Generate some ticks (e.g., 5)
      const ticks = Array.from({ length: 5 }, (_, i) => Math.round(min + ((max - min) * i) / 4));
      // Format as your chart does
      const formatted = ticks.map(
        (v) => formatNumber(v, { compact: true }) + (percentage ? '%' : ''),
      );
      // Measure each
      const maxWidth = Math.max(...formatted.map((label) => getTextWidth(label)));
      return Math.min(Math.max(maxWidth + 10, 30), 80); // 10px padding, min 30, max 80
    }
  }, [data, isHorizontal, percentage]);

  const shouldRotateLabels = useMemo(() => {
    return data.length > 20;
  }, [data.length]);

  // Update the useEffect to use more available space
  useEffect(() => {
    const adjustVisibleLegends = () => {
      if (!legendContainerRef.current) return;

      const containerWidth = legendContainerRef.current.offsetWidth;
      const legendElems = legendContainerRef.current.querySelectorAll('.legend-item');
      let totalWidth = 0;
      let visibleCount = 0;

      // Calculate how many legends fit within 95% of the container width
      // Leave just enough space for the "+more" button if needed
      legendElems.forEach((elem) => {
        const elemWidth = (elem as HTMLElement).offsetWidth + 16; // width + gap
        if (totalWidth + elemWidth < containerWidth * 0.95) {
          // Increased from 0.8 to 0.95
          totalWidth += elemWidth;
          visibleCount++;
        }
      });

      setVisibleLegendCount(Math.max(visibleCount, 1)); // Ensure at least 1 is visible
    };

    // Run once on mount and when window is resized
    adjustVisibleLegends();
    const resizeObserver = new ResizeObserver(adjustVisibleLegends);
    if (legendContainerRef.current) {
      resizeObserver.observe(legendContainerRef.current);
    }

    return () => {
      resizeObserver.disconnect();
    };
  }, [availableKeys.length]);

  // Add a memoized calculation for the max domain when in percentage mode
  const maxDomainValue = useMemo(() => {
    if (!percentage) return undefined;

    // Find the maximum transfer rate in the data
    const maxValue = Math.max(...data.map((item) => item._totalWeightedRate || 0));
    // Round up to the nearest 10 for a cleaner scale
    return Math.min(Math.ceil(maxValue / 10) * 10, 100);
  }, [data, percentage]);

  // Add this new memo to maintain consistent color mapping
  const keyColorMap = useMemo(() => {
    // If custom colors are provided, use them
    if (customColorMap) {
      return availableKeys.reduce(
        (acc, key) => {
          // Use custom color if available, otherwise fall back to the default color
          acc[key] = customColorMap[key] || getChartColor(availableKeys.indexOf(key));
          return acc;
        },
        {} as Record<string, string>,
      );
    }

    // Default color generation
    return availableKeys.reduce(
      (acc, key, index) => {
        acc[key] = getChartColor(index);
        return acc;
      },
      {} as Record<string, string>,
    );
  }, [availableKeys, customColorMap]);

  if (isLoading) {
    return <ChartSkeleton minHeight={height} />;
  }

  if (!data?.length) return <NoResults height={height} />;

  return (
    <Card
      ref={cardRef}
      className="p-2 bg-gradient-to-t from-neutral-400/10 dark:from-slate-500/10 to-transparent backdrop-blur-xl rounded-xl flex flex-col justify-between shadow-lg border border-border/30 transition-all duration-100 h-full overflow-hidden"
      style={{ cursor: onBarClick ? 'pointer' : 'default' }}
    >
      <CardHeader className="p-4 relative overflow-x-hidden">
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
      <CardContent className="relative py-2 flex-grow flex flex-col justify-between">
        <ResponsiveContainer width="100%" height={height}>
          <BarChart
            layout={isHorizontal ? 'vertical' : 'horizontal'}
            data={data}
            margin={{
              top: 5,
              right: isHorizontal ? 60 : 30,
              left: isHorizontal ? 0 : 0, // Match the YAxis width
              bottom: 30,
            }}
            onMouseMove={(state) => {
              if (state?.activePayload?.[0]) {
                setActiveHoverBar(state.activePayload[0].payload.name.toString());
              }
            }}
            onMouseLeave={() => {
              setActiveHoverBar(null);
            }}
            onClick={(data) => {
              if (onBarClick && data?.activePayload?.[0]) {
                onBarClick(data);
              }
            }}
            barCategoryGap="20%"
          >
            <CartesianGrid
              strokeDasharray="3 3"
              vertical={isHorizontal ? true : false}
              horizontal={isHorizontal ? false : true}
              stroke="rgba(255,255,255,0.1)"
            />
            <XAxis
              type={isHorizontal ? 'number' : 'category'}
              dataKey={isHorizontal ? undefined : 'name'}
              axisLine={false}
              tickLine={false}
              tick={(props) => {
                const { x, y, payload } = props;
                // Calculate dynamic font size based on number of ticks
                const baseFontSize = 12;
                const minFontSize = 10;
                const tickCount = data.length;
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
                      {isHorizontal
                        ? formatNumber(payload.value, {
                            compact: !percentage,
                          }) + (percentage ? '%' : '')
                        : (() => {
                            const dateStr = getChartTooltipDate({
                              timestamp: payload.value,
                              timezone: timezone,
                              timeRange: timeRange,
                              timeRangeStart: timeRangeStart,
                              timeRangeEnd: timeRangeEnd,
                            });
                            return dateStr === payload.value
                              ? stringToSentenceCase(
                                  truncateString({
                                    str: payload.value,
                                    length: 20,
                                  }),
                                )
                              : dateStr;
                          })()}
                    </text>
                  </g>
                );
              }}
              height={xAxisProps?.height ? xAxisProps?.height : shouldRotateLabels ? 60 : 30}
              domain={
                isHorizontal ? (percentage ? [0, maxDomainValue || 'auto'] : undefined) : undefined
              }
              interval={0}
            />
            <YAxis
              type={isHorizontal ? 'category' : 'number'}
              dataKey={isHorizontal ? 'name' : undefined}
              axisLine={false}
              tickLine={false}
              width={calculateYAxisWidth}
              interval={isHorizontal ? 0 : undefined}
              tick={(props) => {
                const { x, y, payload } = props;
                let text = '';

                if (isHorizontal) {
                  text = stringToSentenceCase(payload.value);
                  if (text.length > 15) {
                    const wrappedLines = wrapTextToArray(text, 15, 3);
                    return (
                      <g transform={`translate(${x},${y})`}>
                        {wrappedLines.map((line, index) => (
                          <text
                            key={index}
                            x={0}
                            y={index * 16}
                            dy={
                              wrappedLines?.length === 1 ? 0 : wrappedLines?.length === 2 ? -5 : -10
                            }
                            textAnchor="end"
                            fill="#9ca3af"
                            fontSize={12}
                            fontWeight={400}
                          >
                            {line}
                          </text>
                        ))}
                      </g>
                    );
                  }
                } else {
                  const isWholeNumber = Math.round(payload.value) === payload.value;
                  if (isWholeNumber) {
                    text =
                      formatNumber(payload.value, {
                        compact: true,
                      }) + (percentage ? '%' : '');
                  }
                }

                // Calculate dynamic font size based on number of ticks
                const baseFontSize = 12;
                const minFontSize = 8;
                const tickCount = data.length;
                const dynamicFontSize = Math.max(
                  minFontSize,
                  Math.min(baseFontSize, baseFontSize * (20 / tickCount)),
                );

                return (
                  <g
                    style={{
                      cursor: isHorizontal && onLegendItemClick ? 'pointer' : 'default',
                    }}
                    onClick={() => {
                      if (isHorizontal && onLegendItemClick) {
                        onLegendItemClick(payload.value);
                      }
                    }}
                  >
                    <text
                      x={x}
                      y={y}
                      dy={5}
                      textAnchor="end"
                      fill="#9ca3af"
                      fontSize={dynamicFontSize}
                      fontWeight={400}
                    >
                      {text}
                    </text>
                  </g>
                );
              }}
              domain={maxDomain ? [0, maxDomain] : ['auto', 'auto']}
            />
            <Tooltip
              content={({ payload, label }) => {
                if (!payload || !payload.length) return null;

                // Process payload to merge comparison data
                let processedPayload = payload.map((p) => ({
                  ...p,
                  // Use tooltipValue if available, otherwise use the regular value
                  value:
                    p.dataKey !== undefined && typeof p.dataKey !== 'function'
                      ? p.payload[p.dataKey]?.tooltipValue !== undefined
                        ? p.payload[p.dataKey].tooltipValue
                        : p.value
                      : p.value,
                }));

                // If comparison data exists, merge it side-by-side
                if (comparisonData && comparisonData.length > 0) {
                  const mergedPayload: any[] = [];

                  processedPayload.forEach((item) => {
                    // Skip comparison items (they're prefixed with "Comparison -")
                    if (typeof item.name === 'string' && item.name.startsWith('Comparison -'))
                      return;

                    // Find matching comparison item
                    const comparisonItem = processedPayload.find(
                      (p) => p.name === `Comparison - ${item.name}`,
                    );

                    // Add comparison data if found
                    if (comparisonItem) {
                      mergedPayload.push({
                        ...item,
                        comparisonValue: comparisonItem.value,
                        version: comparisonVersion,
                        mainVersion: mainVersion,
                      });
                    } else {
                      mergedPayload.push(item);
                    }
                  });

                  processedPayload = mergedPayload;
                } else {
                  // In non-comparison mode, still filter out any "Comparison -" items
                  processedPayload = processedPayload.filter(
                    (item) =>
                      !(typeof item.name === 'string' && item.name.startsWith('Comparison -')),
                  );
                }

                return (
                  <ChartTooltip
                    payload={processedPayload}
                    label={label}
                    timeRange={timeRange}
                    timeRangeStart={timeRangeStart}
                    timeRangeEnd={timeRangeEnd}
                    selectedKeys={selectedKeys}
                    tooltipTitle={tooltipTitle}
                    timezone={timezone}
                    valueFormatter={(value) => {
                      if (valueKey?.name && payload?.[0]?.payload?.[valueKey.name]) {
                        return (
                          valueKey.formatter?.(payload[0].payload[valueKey.name]) ??
                          (percentage
                            ? formatPercentage(value)
                            : formatNumber(value, {
                                compact: false,
                              }))
                        );
                      }
                      return percentage
                        ? formatPercentage(value)
                        : formatNumber(value, {
                            compact: false,
                          });
                    }}
                  />
                );
              }}
              cursor={{
                stroke: 'var(--border)',
                strokeWidth: 1,
                strokeDasharray: '4 4',
                fill: 'transparent',
              }}
            />

            {/* Add comparison bars if comparison data exists */}
            {comparisonData &&
              comparisonData.length > 0 &&
              comparisonData[0]?.chart_data?.map((series) => (
                <Bar
                  key={`comparison-${series.name}`}
                  className={onBarClick ? 'cursor-pointer' : ''}
                  dataKey={(item) => {
                    // Find the data point that matches this item's name (time period)
                    const comparisonDataPoint = series.data.find(
                      (dp) =>
                        (typeof dp.label === 'number' ? dp.label.toString() : dp.label) ===
                        item.name,
                    );

                    // Store the comparison value in the item for tooltip access
                    if (comparisonDataPoint) {
                      item[`comparison_${series.name}`] = comparisonDataPoint.value || 0;
                    }

                    return comparisonDataPoint?.value || 0;
                  }}
                  name={`Comparison - ${series.name}`}
                  fill={
                    isHorizontal && series.name
                      ? keyColorMap[series.name] || 'var(--theme-purple-600)'
                      : 'var(--theme-purple-600)'
                  }
                  stackId="comparison-stack"
                  isAnimationActive={false}
                  shape={(props: unknown) => {
                    const shapeProps = props as ShapeProps;

                    if (shapeProps.height === 0) {
                      return <rect width={0} height={0} />;
                    }

                    const isLastBar =
                      series.name === comparisonData[0]?.chart_data?.map((s) => s.name).pop();

                    return (
                      <RoundedStackCell
                        {...shapeProps}
                        isLastBar={isLastBar}
                        isHorizontal={false}
                        opacity={
                          activeHoverBar === null || shapeProps.payload.name === activeHoverBar
                            ? 0.2
                            : 0.06
                        }
                      />
                    );
                  }}
                />
              ))}
            {isHorizontal
              ? (() => {
                  // First collect all unique IDs to maintain consistent colors
                  const uniqueIds = new Set();
                  data.forEach((item) => {
                    Object.entries(item).forEach(([key, val]) => {
                      if (typeof val === 'object' && val !== null && 'id' in val && val.id) {
                        uniqueIds.add(val.id);
                      }
                    });
                  });

                  // Map through each data item
                  return data
                    .map((item) => {
                      // Get all values for this item
                      const values: ValueItem[] = [];
                      Object.entries(item).forEach(([key, val]) => {
                        if (
                          key !== 'name' &&
                          !key.startsWith('_') &&
                          typeof val === 'object' &&
                          val !== null &&
                          'id' in val &&
                          'value' in val &&
                          val.id &&
                          val.value !== undefined &&
                          selectedKeys.includes(val.id)
                        ) {
                          values.push({
                            key,
                            id: val.id,
                            value: val.value,
                          });
                        }
                      });

                      // Sort values for this specific item
                      const sortedValues = values.sort((a, b) => b.value - a.value);

                      // Calculate the total value for proportional distribution if needed
                      const totalValue = sortedValues.reduce((sum, { value }) => sum + value, 0);

                      // For percentage mode, we need to create segments that:
                      // 1. Together add up to the _totalWeightedRate
                      // 2. Are proportionally sized based on their relative values
                      return sortedValues.map(({ key, id, value }, valueIndex) => {
                        // For percentage mode, calculate proportional segment sizes
                        let actualValue = value;

                        if (percentage && item._totalWeightedRate !== undefined) {
                          if (totalValue > 0) {
                            // Calculate this segment's proportion of the total
                            const proportion = value / totalValue;
                            // Scale it to be a proportion of the total bar length (_totalWeightedRate)
                            actualValue = proportion * item._totalWeightedRate;
                          } else {
                            // If there are no values but there is a rate, show the full rate
                            // for the first item only
                            actualValue = valueIndex === 0 ? item._totalWeightedRate : 0;
                          }
                        }

                        return (
                          <Bar
                            key={`${item.name}-${id}`}
                            dataKey={(dataItem) => {
                              if (dataItem === item && dataItem[key]?.id === id) {
                                return actualValue;
                              }
                              return null;
                            }}
                            className={'cursor-pointer'}
                            name={id}
                            onClick={(data) => {
                              if (data?.[`${key}`]?.on_click) {
                                // Include agent template and agent versions from global filter
                                const enhancedPayload = {
                                  ...data?.[`${key}`].on_click,
                                  selected_agent_template_id:
                                    globalTicketFilter.selected_agent_template_id,
                                  agent_versions: globalTicketFilter.agent_versions,
                                };
                                handleFilterTicketsTableFromMetric(enhancedPayload);
                              }
                            }}
                            fill={keyColorMap[id]}
                            stackId="stack"
                            isAnimationActive={false}
                            shape={(props: unknown) => {
                              const shapeProps = props as ShapeProps;

                              if (actualValue === 0) {
                                return <rect width={0} height={0} />;
                              }

                              const isLastBar =
                                valueIndex ===
                                sortedValues.filter(
                                  (v) => v.value !== 0 && selectedKeys.includes(v.id),
                                ).length -
                                  1;

                              return (
                                <RoundedStackCell
                                  {...shapeProps}
                                  isLastBar={isLastBar}
                                  isHorizontal={isHorizontal}
                                  opacity={
                                    activeHoverBar === null ||
                                    shapeProps.payload.name === activeHoverBar
                                      ? 1
                                      : 0.3
                                  }
                                />
                              );
                            }}
                            label={
                              valueIndex === sortedValues.length - 1 &&
                              (valueIndex !== 0 || sortedValues?.length === 1) &&
                              isHorizontal
                                ? (props) =>
                                    renderFloatingBarLabel({
                                      ...props,
                                      data: data.map((item) => ({
                                        ...item,
                                        _total: Object.values(item)
                                          .filter(
                                            (
                                              val,
                                            ): val is {
                                              value: number;
                                            } =>
                                              typeof val === 'object' &&
                                              val !== null &&
                                              'value' in val &&
                                              val.value !== undefined,
                                          )
                                          .reduce((sum, val) => sum + (val.value || 0), 0),
                                        _totalPercentage: Object.values(item)
                                          .filter(
                                            (
                                              val,
                                            ): val is {
                                              value: number;
                                            } =>
                                              typeof val === 'object' &&
                                              val !== null &&
                                              'value' in val &&
                                              val.value !== undefined,
                                          )
                                          .reduce((sum, val) => sum + (val.value || 0), 0),
                                      })),
                                      isPercentage: percentage,
                                    })
                                : undefined
                            }
                          />
                        );
                      });
                    })
                    .flat();
                })()
              : // Vertical bar logic (restored original)
                availableKeys
                  .filter((key) => {
                    const keyString = String(key);
                    return (
                      !keyString.startsWith('_') &&
                      keyString !== 'name' &&
                      selectedKeys.includes(keyString)
                    );
                  })
                  .map((key) => (
                    <Bar
                      key={key}
                      className={'cursor-pointer'}
                      dataKey={key}
                      name={key}
                      onClick={(data) => {
                        if (data?.[`${key}_on_click`]) {
                          // Include agent template and agent versions from global filter
                          const enhancedPayload = {
                            ...data[`${key}_on_click`],
                            selected_agent_template_id:
                              globalTicketFilter.selected_agent_template_id,
                            agent_versions: globalTicketFilter.agent_versions,
                          };
                          handleFilterTicketsTableFromMetric(enhancedPayload);
                        }
                      }}
                      fill={keyColorMap[key]}
                      stackId="stack"
                      isAnimationActive={false}
                      shape={(props: unknown) => {
                        const shapeProps = props as ShapeProps;

                        if (shapeProps.height === 0) {
                          return <rect width={0} height={0} />;
                        }

                        const isLastBar =
                          key ===
                          availableKeys
                            .filter((candidateKey) => {
                              const candidateKeyString = String(candidateKey);
                              return (
                                !candidateKeyString.startsWith('_') &&
                                candidateKeyString !== 'name' &&
                                selectedKeys.includes(candidateKeyString)
                              );
                            })
                            .filter((candidateKey) => {
                              const value = shapeProps.payload[candidateKey];
                              return value !== 0 && value !== undefined;
                            })
                            .pop();

                        return (
                          <RoundedStackCell
                            {...shapeProps}
                            isLastBar={isLastBar}
                            isHorizontal={isHorizontal}
                            opacity={
                              activeHoverBar === null || shapeProps.payload.name === activeHoverBar
                                ? 1
                                : 0.3
                            }
                          />
                        );
                      }}
                    />
                  ))}
          </BarChart>
        </ResponsiveContainer>

        {isShowLegend && (
          <div className="w-full flex justify-center mt-1 mb-2">
            <ChartLegend
              keys={availableKeys}
              colors={availableKeys.map((key) => keyColorMap[key])}
              selectedKeys={selectedKeys}
              onLegendClick={(key) => {
                const legendItem = legendItems?.find((item) => item.key === key);
                if (legendItem?.on_click) {
                  // Create a new object with the same structure but filtered values
                  const filteredOnClick = Object.entries(legendItem.on_click).reduce(
                    (acc, [k, v]) => {
                      // If the value is an array, filter it to only include items matching the key
                      if (Array.isArray(v)) {
                        if (k === 'agents') {
                          // For agents, preserve the full object structure
                          acc[k] = v.filter(
                            (item) => item.agent_name?.toLowerCase() === key.toLowerCase(),
                          );
                        } else {
                          acc[k] = v.filter((item) =>
                            typeof item === 'string'
                              ? item.toLowerCase() === key.toLowerCase()
                              : item.name?.toLowerCase() === key.toLowerCase(),
                          );
                        }
                      } else {
                        acc[k] = v;
                      }
                      return acc;
                    },
                    {} as Record<string, unknown>,
                  );

                  // Use custom handler if provided, otherwise default to tickets navigation
                  if (onLegendItemClick) {
                    // Compute how many keys remain after conditioning on this selection
                    const remainingAfterClick = selectedKeys.filter((k) => k !== key).length;
                    // Do not mutate selectedKeys locally when using custom drilldown; let the new data drive visibility
                    onLegendItemClick({
                      ...filteredOnClick,
                      __legend_key__: key,
                      __remaining_after_click__: remainingAfterClick,
                    });
                  } else {
                    handleFilterTicketsTableFromMetric({
                      ...filteredOnClick,
                      selected_agent_template_id: globalTicketFilter.selected_agent_template_id,
                      agent_versions: globalTicketFilter.agent_versions,
                    });
                  }
                }
              }}
              containerWidth={cardWidth}
            />
          </div>
        )}

        {/* Collapsed legend display */}
        {!isShowLegend && collapsedLegendLabel && (
          <div className="w-full flex justify-center mt-1 mb-2">
            <div className="px-2 py-1 text-xs rounded-full bg-background-secondary/60 border border-border text-primary">
              {collapsedLegendLabel}
            </div>
          </div>
        )}
      </CardContent>
    </Card>
  );
};
