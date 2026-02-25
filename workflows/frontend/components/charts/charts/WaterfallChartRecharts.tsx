import React, { useMemo, useState } from 'react';
import { BarChart, Bar, XAxis, YAxis, Tooltip, ResponsiveContainer, ReferenceLine } from 'recharts';
import { ChartSkeleton } from '../components/ChartSkeleton';
import { NoResults } from '../components/NoResults';
import {
  InsightImprovementDirection,
  InsightTicketStatistics,
} from '@/app/(dashboard)/insights/types';
import { useThemeColors } from '@/hooks/useThemeColors';

interface ProcessedChartItem extends ChartInsightItem {
  originalIndex: number;
  start?: number;
  hidden?: number;
  total?: number;
  displayValue?: string;
  fill?: string;
  isMiscellaneous?: boolean;
  isCollapsedGroup?: boolean;
}

export interface ChartInsightItem {
  name: string;
  value: number;
  description?: string;
  ticketCount?: number;
  direction: InsightImprovementDirection;
  [key: string]: unknown;
}

interface WaterfallChartProps {
  data: ChartInsightItem[];
  ticket_statistics: InsightTicketStatistics;
  header?: React.ReactNode;
  isLoading?: boolean;
  height?: number;
  className?: string;
  onItemClick?: (item: ChartInsightItem, index: number) => void;
  rightSlot?: React.ReactNode;
  selectedIndex?: number | null;
  /** When true, shows Y-axis labels in a fixed column with scrollable bars */
  compact?: boolean;
}

// Static bar color
const STATIC_BAR_COLOR = '#22c55e'; // Green 500

// Helper to get color based on progress (red = high priority -> green = lower priority)
// Using static color for now - uncomment the logic below to re-enable progressive colors
const getProgressiveColor = (_index: number, _total: number) => {
  return STATIC_BAR_COLOR;

  // COMMENTED OUT: Progressive color logic - may re-enable later
  // if (total <= 1) return "#ef4444";
  //
  // const colors = [
  //     "#ef4444", // Red 500
  //     "#f97316", // Orange 500
  //     "#eab308", // Yellow 500
  //     "#22c55e", // Green 500
  // ];
  //
  // const ratio = index / (total - 1);
  //
  // if (ratio < 0.25) return colors[0];
  // if (ratio < 0.5) return colors[1];
  // if (ratio < 0.75) return colors[2];
  // return colors[3];
};

const CustomTooltip = ({ active, payload }: any) => {
  if (active && payload && payload.length) {
    const data = payload[0].payload;
    return (
      <div className="bg-background-secondary border border-border p-3 rounded shadow-lg text-sm max-w-[300px] z-50">
        <div className="flex items-center gap-2 mb-2">
          <div
            className="w-3 h-3 rounded-full"
            style={{ backgroundColor: data.fill || '#414343' }}
          />
          <p className="font-semibold text-primary">{data.name}</p>
        </div>
        <div className="space-y-1 text-secondary pl-5">
          <div className="flex items-center gap-2">
            <span className="text-secondary">Improvement:</span>
            <span className="font-medium" style={{ color: data.fill }}>
              +{data.value?.toFixed(1)}%
            </span>
          </div>
          {data.ticketCount !== undefined && (
            <div className="flex items-center gap-2">
              <span className="text-secondary">Tickets:</span>
              <span className="text-primary font-medium">{data.ticketCount}</span>
            </div>
          )}
          {data.description && (
            <p className="text-xs mt-2 border-t border-border pt-2 leading-relaxed">
              {data.description}
            </p>
          )}
        </div>
      </div>
    );
  }
  return null;
};

export const WaterfallChartRecharts = ({
  data,
  ticket_statistics,
  header,
  isLoading = false,
  height,
  className = '',
  onItemClick,
  rightSlot,
  selectedIndex = null,
  compact = false,
}: WaterfallChartProps) => {
  const [isMiscExpanded, setIsMiscExpanded] = useState(false);
  const containerRef = React.useRef<HTMLDivElement>(null);
  const {
    primary: primaryColor,
    secondary: secondaryColor,
    selected: selectedColor,
    selectedRowHighlight,
    selectedRowBorder,
    isDark,
  } = useThemeColors();

  const validData = useMemo((): ProcessedChartItem[] => {
    if (!data) return [];
    return data
      .map((item, index) => ({ ...item, originalIndex: index }))
      .filter((d) => !isNaN(d.value) && d.value > 0) as ProcessedChartItem[];
  }, [data]);

  const totalImprovement = useMemo(() => {
    return validData.reduce((sum, item) => sum + item.value, 0);
  }, [validData]);

  const baseValue = useMemo(() => {
    return ticket_statistics?.percentage_with_signal ?? 0;
  }, [ticket_statistics]);

  // Calculate the max value for the chart domain (relative to baseline)
  const maxValue = useMemo(() => {
    return Math.ceil(totalImprovement * 1.2);
  }, [totalImprovement]);

  const processedData = useMemo(() => {
    if (!validData.length) return [];

    const threshold = totalImprovement * 0.03;
    const main: ProcessedChartItem[] = [];
    const misc: ProcessedChartItem[] = [];

    validData.forEach((item) => {
      if (item.value >= threshold) {
        main.push(item);
      } else {
        misc.push({ ...item, isMiscellaneous: true });
      }
    });

    let displayItems: ProcessedChartItem[] = [...main];

    if (misc.length > 0) {
      if (isMiscExpanded) {
        displayItems = [...displayItems, ...misc];
      } else {
        const miscSum = misc.reduce((sum, item) => sum + item.value, 0);
        displayItems.push({
          name: `${misc.length} Other Insights`,
          value: miscSum,
          description: `${misc.length} smaller improvement opportunities`,
          isMiscellaneous: true,
          isCollapsedGroup: true,
          ticketCount: misc.reduce((sum, item) => sum + (item.ticketCount || 0), 0),
          originalIndex: -1,
          direction: InsightImprovementDirection.DECREASE,
        });
      }
    }

    // For waterfall effect: each bar has a hidden offset and the visible value
    // We use "total" (hidden + value) as the dataKey, then custom shape renders only the value portion
    let cumulativeOffset = 0;
    const chartData = displayItems.map((item, index) => {
      const color = getProgressiveColor(index, displayItems.length);
      const hidden = cumulativeOffset;
      cumulativeOffset += item.value;

      return {
        ...item,
        start: baseValue + hidden,
        hidden,
        // Total is used for bar sizing, custom shape renders only the value portion
        total: hidden + item.value,
        displayValue: `+${item.value.toFixed(1)}%`,
        fill: color,
      };
    });

    return chartData;
  }, [validData, isMiscExpanded, totalImprovement, baseValue]);

  React.useEffect(() => {
    if (selectedIndex === null || isMiscExpanded) return;

    const selectedItem = validData.find((item) => item.originalIndex === selectedIndex);
    if (!selectedItem) return;

    const threshold = totalImprovement * 0.03;
    if (selectedItem.value < threshold) {
      setIsMiscExpanded(true);
    }
  }, [selectedIndex, validData, totalImprovement, isMiscExpanded]);

  const firstMiscIndex = useMemo(() => {
    return processedData.findIndex((d) => d.isMiscellaneous);
  }, [processedData]);

  const lastMainItem = useMemo(() => {
    const threshold = totalImprovement * 0.03;
    const mainItems = validData.filter((item) => item.value >= threshold);
    return mainItems.length > 0 ? mainItems[mainItems.length - 1] : null;
  }, [validData, totalImprovement]);

  const isSelectedMiscItem = useMemo(() => {
    if (selectedIndex === null) return false;
    const selectedItem = validData.find((item) => item.originalIndex === selectedIndex);
    if (!selectedItem) return false;
    const threshold = totalImprovement * 0.03;
    return selectedItem.value < threshold;
  }, [selectedIndex, validData, totalImprovement]);

  const handleCollapse = () => {
    if (isSelectedMiscItem && lastMainItem && onItemClick) {
      onItemClick(lastMainItem, lastMainItem.originalIndex);
    }
    setIsMiscExpanded(false);
  };

  const handleBarClick = (data: ProcessedChartItem, index: number) => {
    if (data.isCollapsedGroup) {
      setIsMiscExpanded(true);
      return;
    }
    if (onItemClick && data.originalIndex !== undefined && data.originalIndex !== -1) {
      onItemClick(data, index);
    }
  };

  if (isLoading) {
    return <ChartSkeleton minHeight={height || 400} label="Loading insights…" />;
  }

  if (!validData.length) {
    return <NoResults height={height || 400} />;
  }

  const rowHeight = 48;
  const minChartHeight = 200;
  const calculatedHeight = Math.max(minChartHeight, processedData.length * rowHeight + 80);
  const chartHeight = height || calculatedHeight;

  const CustomYAxisTick = (props: any) => {
    const { x, y, payload } = props;
    const item = processedData.find((d) => d.name === payload.value);
    const itemIndex = processedData.findIndex((d) => d.name === payload.value);
    const isSelected = selectedIndex !== null && item?.originalIndex === selectedIndex;
    const isCollapsedGroup = item?.isCollapsedGroup;

    const maxLength = 50;
    const displayName =
      payload.value.length > maxLength
        ? payload.value.substring(0, maxLength) + '…'
        : payload.value;

    // Determine fill color based on state and theme
    let fillColor: string;
    if (isSelected) {
      fillColor = selectedColor;
    } else if (isCollapsedGroup) {
      fillColor = isDark ? '#666666' : '#999999';
    } else {
      fillColor = isDark ? 'rgba(255, 255, 255, 0.5)' : secondaryColor;
    }

    return (
      <g transform={`translate(${x},${y})`}>
        <text
          x={-8}
          y={0}
          dy={4}
          textAnchor="end"
          fill={fillColor}
          fontSize={12}
          className="cursor-pointer"
          onClick={(e) => {
            e.stopPropagation();
            if (item) handleBarClick(item, itemIndex);
          }}
        >
          {displayName}
        </text>
      </g>
    );
  };

  if (compact) {
    const compactRowHeight = 48;
    const compactChartWidth = 500;

    return (
      <div ref={containerRef} className={`${className}`}>
        {(header || rightSlot) && (
          <div className="flex items-center justify-between mb-3 px-1">
            <div className="text-sm font-medium text-muted-foreground">{header}</div>
            {rightSlot && <div>{rightSlot}</div>}
          </div>
        )}

        <div className="flex" style={{ height: chartHeight }}>
          {/* Y-axis labels column */}
          <div className="shrink-0 w-[260px] border-r border-border/30 pr-2">
            <div className="pt-[40px]">
              {processedData.map((item, index) => {
                const isSelected = selectedIndex !== null && item.originalIndex === selectedIndex;
                const isCollapsedGroup = item.isCollapsedGroup;
                const maxLength = 38;
                const displayName =
                  item.name.length > maxLength
                    ? item.name.substring(0, maxLength) + '…'
                    : item.name;

                return (
                  <div
                    key={`label-${index}`}
                    className={`flex items-center transition-all duration-150 rounded-md px-2 cursor-pointer ${
                      isSelected
                        ? isDark
                          ? 'bg-white/10'
                          : 'bg-primary/10'
                        : isDark
                          ? 'hover:bg-white/5'
                          : 'hover:bg-primary/5'
                    }`}
                    style={{ height: compactRowHeight }}
                    onClick={() => handleBarClick(item, index)}
                  >
                    <span
                      className={`text-xs truncate ${
                        isSelected
                          ? 'text-primary dark:text-white font-semibold'
                          : isCollapsedGroup
                            ? 'text-muted-foreground italic'
                            : 'text-secondary dark:text-white/70'
                      }`}
                    >
                      {displayName}
                    </span>
                  </div>
                );
              })}
            </div>
          </div>

          {/* Bar chart area (extends beyond viewport for page scroll) */}
          <div
            className="shrink-0"
            style={{ width: compactChartWidth, height: '100%' }}
            key={`compact-chart-${processedData.length}-${isMiscExpanded}`}
          >
            <ResponsiveContainer width="100%" height="100%">
              <BarChart
                data={processedData}
                layout="vertical"
                margin={{ top: 40, right: 80, left: 16, bottom: 20 }}
                barCategoryGap="20%"
              >
                <XAxis
                  type="number"
                  domain={[0, maxValue]}
                  tickFormatter={(val) => `${(baseValue + val).toFixed(0)}%`}
                  stroke="#888"
                  fontSize={10}
                  axisLine={{ stroke: '#444' }}
                  tickLine={false}
                />

                <YAxis type="category" dataKey="name" hide width={0} />

                <Tooltip content={<CustomTooltip />} cursor={{ fill: 'rgba(255,255,255,0.03)' }} />

                {/* Single bar using total for sizing, custom shape renders only the visible portion */}
                <Bar
                  dataKey="total"
                  radius={[0, 4, 4, 0]}
                  className="cursor-pointer"
                  shape={(props: any) => {
                    const { x, y, width, height, index } = props;
                    const item = processedData[index];
                    if (!item) return <g />;

                    const isSelected =
                      selectedIndex !== null && item.originalIndex === selectedIndex;
                    const isHighestImpact = index === 0 && !item.isCollapsedGroup;

                    // Calculate the visible bar position
                    const totalValue = item.total || 0;
                    const hiddenValue = item.hidden || 0;
                    const valueAmount = item.value || 0;

                    const pixelsPerUnit = totalValue > 0 ? width / totalValue : 0;
                    const barStartX = x + hiddenValue * pixelsPerUnit;
                    const barWidth = valueAmount * pixelsPerUnit;

                    return (
                      <g>
                        <rect
                          x={0}
                          y={y - 4}
                          width="100%"
                          height={height + 8}
                          fill={isSelected ? selectedRowHighlight : 'transparent'}
                          rx={4}
                          className="cursor-pointer"
                          onClick={() => handleBarClick(item, index)}
                        />
                        <rect
                          x={barStartX}
                          y={y}
                          width={Math.max(barWidth, 2)}
                          height={height}
                          fill={item.fill}
                          rx={4}
                          stroke={isSelected ? selectedRowBorder : 'transparent'}
                          strokeWidth={isSelected ? 2 : 0}
                          className="pointer-events-none"
                          style={{
                            filter: isSelected
                              ? isDark
                                ? 'brightness(1.05)'
                                : 'brightness(0.95)'
                              : undefined,
                          }}
                        />
                        <text
                          x={barStartX + barWidth + 6}
                          y={y + height / 2 + 4}
                          fill={
                            isSelected
                              ? selectedColor
                              : isDark
                                ? 'rgba(255,255,255,0.6)'
                                : secondaryColor
                          }
                          fontSize={11}
                          fontWeight={isSelected ? 600 : 400}
                          className="pointer-events-none"
                        >
                          {item.displayValue}
                        </text>
                        {/* Highest Impact indicator */}
                        {isHighestImpact && (
                          <g>
                            <rect
                              x={barStartX + barWidth + 52}
                              y={y + height / 2 - 8}
                              width={95}
                              height={16}
                              rx={8}
                              fill="rgba(251, 191, 36, 0.15)"
                              stroke="rgba(251, 191, 36, 0.4)"
                              strokeWidth={1}
                            />
                            <text
                              x={barStartX + barWidth + 52 + 95 / 2}
                              y={y + height / 2}
                              textAnchor="middle"
                              dominantBaseline="middle"
                              fill="#fbbf24"
                              fontSize={9}
                              fontWeight={600}
                            >
                              ★ Highest Impact
                            </text>
                          </g>
                        )}
                      </g>
                    );
                  }}
                />

                {/* Baseline vertical line */}
                <ReferenceLine
                  x={0}
                  stroke="#3b82f6"
                  strokeWidth={1}
                  label={(props: any) => {
                    const { viewBox } = props;
                    const text = `Current: ${baseValue.toFixed(1)}%`;
                    const textWidth = text.length * 6 + 12;
                    const badgeX = viewBox.x - textWidth / 2;
                    const badgeY = viewBox.y - 24;
                    return (
                      <g>
                        {/* Connecting line from badge to main line */}
                        <line
                          x1={viewBox.x}
                          y1={badgeY + 18}
                          x2={viewBox.x}
                          y2={viewBox.y}
                          stroke="#3b82f6"
                          strokeWidth={1}
                        />
                        <rect
                          x={badgeX}
                          y={badgeY}
                          width={textWidth}
                          height={18}
                          rx={9}
                          fill="#3b82f6"
                          fillOpacity={0.15}
                          stroke="#3b82f6"
                          strokeWidth={1}
                        />
                        <text
                          x={viewBox.x}
                          y={badgeY + 12}
                          textAnchor="middle"
                          fill="#3b82f6"
                          fontSize={9}
                          fontWeight={500}
                        >
                          {text}
                        </text>
                      </g>
                    );
                  }}
                />

                <ReferenceLine
                  x={totalImprovement}
                  stroke="#22c55e"
                  strokeWidth={1}
                  label={(props: any) => {
                    const { viewBox } = props;
                    const goalValue = baseValue + totalImprovement;
                    const text = `Goal: ${goalValue.toFixed(1)}%`;
                    const textWidth = text.length * 6 + 12;
                    const badgeX = viewBox.x - textWidth / 2;
                    const badgeY = viewBox.y - 24;
                    return (
                      <g>
                        {/* Connecting line from badge to main line */}
                        <line
                          x1={viewBox.x}
                          y1={badgeY + 18}
                          x2={viewBox.x}
                          y2={viewBox.y}
                          stroke="#22c55e"
                          strokeWidth={1}
                        />
                        <rect
                          x={badgeX}
                          y={badgeY}
                          width={textWidth}
                          height={18}
                          rx={9}
                          fill="#22c55e"
                          fillOpacity={0.15}
                          stroke="#22c55e"
                          strokeWidth={1}
                        />
                        <text
                          x={viewBox.x}
                          y={badgeY + 12}
                          textAnchor="middle"
                          fill="#22c55e"
                          fontSize={9}
                          fontWeight={500}
                        >
                          {text}
                        </text>
                      </g>
                    );
                  }}
                />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        {isMiscExpanded && firstMiscIndex !== -1 && (
          <div className="flex justify-start pl-[220px] mt-2">
            <button
              onClick={handleCollapse}
              className="text-xs text-muted-foreground hover:text-primary transition-colors bg-background-secondary px-3 py-1 rounded-full border border-border/50 shadow-sm"
            >
              Collapse Other Insights
            </button>
          </div>
        )}
      </div>
    );
  }

  return (
    <div ref={containerRef} className={`w-full ${className}`}>
      {(header || rightSlot) && (
        <div className="flex items-center justify-between mb-3 px-1">
          <div className="text-lg font-semibold text-primary">{header}</div>
          {rightSlot && <div>{rightSlot}</div>}
        </div>
      )}

      <div
        style={{ height: chartHeight }}
        key={`chart-container-${processedData.length}-${isMiscExpanded}`}
      >
        <ResponsiveContainer width="100%" height="100%">
          <BarChart
            data={processedData}
            layout="vertical"
            margin={{ top: 40, right: 80, left: 16, bottom: 20 }}
            barCategoryGap="20%"
          >
            <XAxis
              type="number"
              domain={[0, maxValue]}
              tickFormatter={(val) => `${(baseValue + val).toFixed(0)}%`}
              stroke="#888"
              fontSize={11}
              axisLine={{ stroke: '#444' }}
              tickLine={false}
            />

            <YAxis
              type="category"
              dataKey="name"
              tick={<CustomYAxisTick />}
              width={320}
              axisLine={false}
              tickLine={false}
            />

            <Tooltip content={<CustomTooltip />} cursor={{ fill: 'rgba(255,255,255,0.03)' }} />

            {/* Single bar using total for sizing, custom shape renders only the visible portion */}
            <Bar
              dataKey="total"
              radius={[0, 4, 4, 0]}
              className="cursor-pointer"
              shape={(props: any) => {
                const { x, y, width, height, index } = props;
                const item = processedData[index];
                if (!item) return <g />;

                const isSelected = selectedIndex !== null && item.originalIndex === selectedIndex;
                const isHighestImpact = index === 0 && !item.isCollapsedGroup;

                // Calculate the visible bar position
                // width corresponds to "total" (hidden + value)
                // We need to render only the "value" portion, starting at "hidden"
                const totalValue = item.total || 0;
                const hiddenValue = item.hidden || 0;
                const valueAmount = item.value || 0;

                const pixelsPerUnit = totalValue > 0 ? width / totalValue : 0;
                const barStartX = x + hiddenValue * pixelsPerUnit;
                const barWidth = valueAmount * pixelsPerUnit;

                return (
                  <g>
                    {/* Full row clickable area */}
                    <rect
                      x={0}
                      y={y - 4}
                      width="100%"
                      height={height + 8}
                      fill={isSelected ? selectedRowHighlight : 'transparent'}
                      rx={4}
                      className="cursor-pointer"
                      onClick={() => handleBarClick(item, index)}
                    />
                    {/* The visible bar (only the value portion) */}
                    <rect
                      x={barStartX}
                      y={y}
                      width={Math.max(barWidth, 2)}
                      height={height}
                      fill={item.fill}
                      rx={4}
                      stroke={isSelected ? selectedRowBorder : 'transparent'}
                      strokeWidth={isSelected ? 2 : 0}
                      className="pointer-events-none"
                      style={{
                        filter: isSelected
                          ? isDark
                            ? 'brightness(1.05)'
                            : 'brightness(0.95)'
                          : undefined,
                      }}
                    />
                    <text
                      x={barStartX + barWidth + 8}
                      y={y + height / 2 + 4}
                      fill={
                        isSelected
                          ? selectedColor
                          : isDark
                            ? 'rgba(255,255,255,0.6)'
                            : secondaryColor
                      }
                      fontSize={12}
                      fontWeight={isSelected ? 600 : 400}
                      className="pointer-events-none"
                    >
                      {item.displayValue}
                    </text>
                    {/* Highest Impact indicator */}
                    {isHighestImpact && (
                      <g>
                        <rect
                          x={barStartX + barWidth + 58}
                          y={y + height / 2 - 9}
                          width={105}
                          height={18}
                          rx={9}
                          fill="rgba(251, 191, 36, 0.15)"
                          stroke="rgba(251, 191, 36, 0.4)"
                          strokeWidth={1}
                        />
                        <text
                          x={barStartX + barWidth + 58 + 105 / 2}
                          y={y + height / 2}
                          textAnchor="middle"
                          dominantBaseline="middle"
                          fill="#fbbf24"
                          fontSize={10}
                          fontWeight={600}
                        >
                          ★ Highest Impact
                        </text>
                      </g>
                    )}
                  </g>
                );
              }}
            />

            {/* Baseline vertical line */}
            <ReferenceLine
              x={0}
              stroke="#3b82f6"
              strokeWidth={1}
              label={(props: any) => {
                const { viewBox } = props;
                const text = `Current: ${baseValue.toFixed(1)}%`;
                const textWidth = text.length * 6 + 16;
                const badgeX = viewBox.x - textWidth / 2;
                const badgeY = viewBox.y - 28;
                return (
                  <g>
                    {/* Connecting line from badge to main line */}
                    <line
                      x1={viewBox.x}
                      y1={badgeY + 20}
                      x2={viewBox.x}
                      y2={viewBox.y}
                      stroke="#3b82f6"
                      strokeWidth={1}
                    />
                    <rect
                      x={badgeX}
                      y={badgeY}
                      width={textWidth}
                      height={20}
                      rx={10}
                      fill="#3b82f6"
                      fillOpacity={0.15}
                      stroke="#3b82f6"
                      strokeWidth={1}
                    />
                    <text
                      x={viewBox.x}
                      y={badgeY + 14}
                      textAnchor="middle"
                      fill="#3b82f6"
                      fontSize={10}
                      fontWeight={500}
                    >
                      {text}
                    </text>
                  </g>
                );
              }}
            />

            <ReferenceLine
              x={totalImprovement}
              stroke="#22c55e"
              strokeWidth={1}
              label={(props: any) => {
                const { viewBox } = props;
                const goalValue = baseValue + totalImprovement;
                const text = `Goal: ${goalValue.toFixed(1)}%`;
                const textWidth = text.length * 6 + 16;
                const badgeX = viewBox.x - textWidth / 2;
                const badgeY = viewBox.y - 28;
                return (
                  <g>
                    {/* Connecting line from badge to main line */}
                    <line
                      x1={viewBox.x}
                      y1={badgeY + 20}
                      x2={viewBox.x}
                      y2={viewBox.y}
                      stroke="#22c55e"
                      strokeWidth={1}
                    />
                    <rect
                      x={badgeX}
                      y={badgeY}
                      width={textWidth}
                      height={20}
                      rx={10}
                      fill="#22c55e"
                      fillOpacity={0.15}
                      stroke="#22c55e"
                      strokeWidth={1}
                    />
                    <text
                      x={viewBox.x}
                      y={badgeY + 14}
                      textAnchor="middle"
                      fill="#22c55e"
                      fontSize={10}
                      fontWeight={500}
                    >
                      {text}
                    </text>
                  </g>
                );
              }}
            />
          </BarChart>
        </ResponsiveContainer>
      </div>

      {isMiscExpanded && firstMiscIndex !== -1 && (
        <div className="flex justify-start pl-[200px] mt-2">
          <button
            onClick={handleCollapse}
            className="text-xs text-muted-foreground hover:text-primary transition-colors bg-background-secondary px-3 py-1 rounded-full border border-border/50 shadow-sm"
          >
            Collapse Other Insights
          </button>
        </div>
      )}
    </div>
  );
};
