import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card';
import React, { useState, useMemo } from 'react';
import {
  Area,
  AreaChart,
  CartesianGrid,
  XAxis,
  YAxis,
  ResponsiveContainer,
  Tooltip,
} from 'recharts';
import { ArrowUpRight, ArrowDownRight, ArrowRight } from 'lucide-react';
import { formatNumber } from '@/app/utils/numbers';
import { ChartSkeleton } from '@/components/charts/components/ChartSkeleton';
import { NoResults } from '@/components/charts/components/NoResults';

export interface AreaChartProps {
  data: { name: string; [key: string]: number | string }[];
  header: React.ReactNode;
  subheader?: string;
  valueLabel?: string;
  maxDomain?: number;
  currentMetric?: {
    value: number;
    previousValue: number;
    change: number;
    direction: 'increase' | 'decrease' | 'constant';
    label: string;
  };
  xAxisProps?: {
    angle?: number;
    dy?: number;
    height?: number;
  };
  isLoading?: boolean;
}

export const MultiSelectAreaChart = ({
  isLoading,
  data,
  header,
  subheader,
  valueLabel = 'Value',
  maxDomain,
  height = 400,
  colors: customColors,
  id,
  showFilter = true,
  yAxisWidth = 35,
  currentMetric,
  xAxisProps,
}: AreaChartProps & {
  id: string;
  height?: number;
  colors?: string[];
  showFilter?: boolean;
  yAxisWidth?: number;
}): React.JSX.Element => {
  const availableKeys = useMemo(
    () => (data?.[0] ? Object.keys(data[0]).filter((key) => key !== 'name') : []),
    [data],
  );

  const [selectedKeys, setSelectedKeys] = useState<string[]>(availableKeys);

  const transformData = (inputData: AreaChartProps['data']) => {
    return inputData.map((item) => {
      const { name, ...rest } = item;
      return {
        year: name,
        ...Object.entries(rest).reduce(
          (acc, [key, value]) => ({
            ...acc,
            [key]: typeof value === 'number' ? value : 0,
          }),
          {},
        ),
      };
    });
  };
  const chartData = useMemo(() => transformData(data), [data]);

  const colors = useMemo(
    () =>
      availableKeys.reduce(
        (acc, key, index) => {
          const colors = customColors || [
            'var(--theme-purple-600)',
            'var(--theme-purple-600)',
            'var(--theme-purple-600)',
            'var(--theme-purple-600)',
          ];
          return {
            ...acc,
            [key]: colors[index % colors.length],
          };
        },
        {} as Record<string, string>,
      ),
    [availableKeys, customColors],
  );

  if (isLoading) {
    return <ChartSkeleton />;
  }

  if (!data?.length) return <NoResults height={height} />;

  return (
    <Card className="bg-gradient-to-t from-neutral-400/10 dark:from-slate-500/10 to-transparent backdrop-blur-xl transition-all duration-100 hover:shadow-lg border border-border/30 h-full rounded-xl">
      <CardHeader className="p-6 relative">
        <CardTitle className="flex justify-between items-center">
          <div className="max-w-[50%]">
            {header}
            {subheader && (
              <div className="text-sm font-normal text-secondary mt-1">{subheader}</div>
            )}
          </div>
          {currentMetric && (
            <div className="flex items-center gap-4">
              <div className="flex flex-col items-start">
                <span className="text-sm font-normal text-secondary">{currentMetric?.label}</span>
                <div className="flex items-center gap-2 mt-1">
                  <span className="text-xl font-semibold">
                    {formatNumber(currentMetric.value, {
                      compact: true,
                    })}
                  </span>
                  <div className="flex items-center">
                    <span className="text-sm text-secondary">
                      {currentMetric.change.toFixed(1)}%
                    </span>
                    {currentMetric.direction === 'increase' ? (
                      <ArrowUpRight className="h-4 w-4 text-secondary" />
                    ) : currentMetric.direction === 'decrease' ? (
                      <ArrowDownRight className="h-4 w-4 text-secondary" />
                    ) : (
                      <ArrowRight className="h-4 w-4 text-muted-foreground" />
                    )}
                  </div>
                </div>
              </div>
            </div>
          )}
        </CardTitle>
      </CardHeader>
      <CardContent className="relative py-2 pl-0">
        <ResponsiveContainer width="100%" height={height}>
          <AreaChart data={chartData} margin={{ top: 20, right: 0, left: 0, bottom: 40 }}>
            <defs>
              {availableKeys.map((key, index) => (
                <linearGradient key={key} id={`color${index}_${id}`} x1="0" y1="0" x2="0" y2="1">
                  <stop offset="5%" stopColor={Object.values(colors)[index]} stopOpacity={0.4} />
                  <stop offset="95%" stopColor="#9333EA" stopOpacity={0.01} />
                </linearGradient>
              ))}
            </defs>
            <CartesianGrid
              strokeDasharray="3 3"
              vertical={false}
              horizontal={true}
              stroke="rgba(255,255,255,0.4)"
            />
            <XAxis
              dataKey="year"
              axisLine={false}
              tickLine={false}
              tick={{
                fill: '#9ca3af',
                fontSize: 12,
                fontWeight: 400,
              }}
              dy={xAxisProps?.dy ?? 12}
              angle={xAxisProps?.angle ?? -45}
              textAnchor="end"
              height={xAxisProps?.height ?? 60}
              tickFormatter={(value) => {
                if (value.length > 12) {
                  return value.slice(0, 11) + '...';
                }
                return value;
              }}
              interval="preserveEnd"
            />
            <YAxis
              axisLine={false}
              tickLine={false}
              tick={{
                fill: '#9ca3af',
                fontSize: 12,
                fontWeight: 400,
                textAnchor: 'end',
              }}
              width={yAxisWidth}
              tickFormatter={(value) => {
                const formatted = formatNumber(value, { compact: true });
                if (formatted.length > 6) {
                  return formatted.slice(0, 5) + '...';
                }
                return formatted;
              }}
              domain={maxDomain ? [0, maxDomain] : ['auto', 'auto']}
              padding={{ top: 20 }}
              allowDataOverflow={false}
              interval="preserveStartEnd"
              tickCount={5}
              minTickGap={20}
            />
            <Tooltip
              content={({ payload, label }) => {
                if (!payload?.length) return null;
                return (
                  <div className="rounded-lg border border-border/40 bg-background/95 p-2 shadow-xl backdrop-blur-sm">
                    <p className="mb-2 text-xs font-medium text-muted-foreground">{label}</p>
                    {payload.map((entry, index) => (
                      <div key={index} className="flex items-center gap-2 py-1">
                        <div
                          className="h-2 w-2 rounded-full"
                          style={{
                            backgroundColor: colors[entry.dataKey as keyof typeof colors],
                          }}
                        />
                        <span className="text-xs font-medium">{valueLabel}:</span>
                        <span className="text-xs text-muted-foreground">
                          {formatNumber(entry.value as number)}
                        </span>
                      </div>
                    ))}
                  </div>
                );
              }}
              cursor={{
                stroke: 'rgba(255, 255, 255, 0.85)',
                strokeWidth: 1.5,
                strokeLinecap: 'round',
                fill: 'rgba(255, 255, 255, 0.05)',
              }}
            />
            {availableKeys
              .filter((key) => selectedKeys.includes(key))
              .map((key) => (
                <Area
                  key={key}
                  type="monotone"
                  fillOpacity={0.3}
                  dataKey={key}
                  name={key.charAt(0).toUpperCase() + key.slice(1)}
                  stroke={colors[key]}
                  fill={`url(#color${availableKeys.indexOf(key)}_${id})`}
                  strokeWidth={2}
                  dot={false}
                  activeDot={{
                    r: 4,
                    strokeWidth: 1,
                    stroke: '#fff',
                    fill: colors[key],
                  }}
                />
              ))}
          </AreaChart>
        </ResponsiveContainer>
      </CardContent>
    </Card>
  );
};
