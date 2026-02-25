import { Card, CardContent, CardHeader } from '@/components/ui/card';
import React, { useState, useMemo } from 'react';
import { Bar, BarChart, CartesianGrid, XAxis, YAxis, ResponsiveContainer, Tooltip } from 'recharts';
import { formatNumber } from '@/app/utils/numbers';
import { ChartSkeleton } from '@/components/charts/components/ChartSkeleton';
import { NoResults } from '@/components/charts/components/NoResults';
import { formatSnakeCase } from '@/app/utils/casing';
import { transformChartDates } from '@/lib/charts/getDateFromEpochName';

export interface BarChartProps {
  data: { name: string; [key: string]: number | string }[];
  header: React.ReactNode;
  subheader?: string;
  valueLabel?: string;
  currentMetric?: {
    value: number;
    previousValue: number;
    change: number;
    previousChange: number;
    direction: 'increase' | 'decrease' | 'constant';
    previousDirection: 'increase' | 'decrease' | 'constant';
    period: string;
  };
  xAxisProps?: {
    angle?: number;
    dy?: number;
    height?: number;
  };
  isLoading?: boolean;
}

export const MultiSelectBarChart = ({
  isLoading,
  data,
  header,
  height = 400,
  colors: customColors,
  showLegend = true,
  yAxisWidth = 35,
  subheader,
  xAxisProps,
  defaultKeys,
}: BarChartProps & {
  id: string;
  height?: number;
  colors?: string[];
  showFilter?: boolean;
  showLegend?: boolean;
  yAxisWidth?: number;
  defaultKeys?: string[];
}): React.JSX.Element => {
  const availableKeys = useMemo(
    () => (data?.[0] ? Object.keys(data[0]).filter((key) => key !== 'name') : []),
    [data],
  );

  const [selectedKeys, setSelectedKeys] = useState<string[]>(defaultKeys || availableKeys || []);

  const chartData = useMemo(() => (data ? transformChartDates(data) : []), [data]);

  const colors = useMemo(
    () =>
      availableKeys.reduce(
        (acc, key, index) => {
          const colors = customColors || [
            'var(--theme-purple-600)',
            'var(--theme-purple-400)',
            'var(--theme-purple-200)',
            'var(--theme-green-600)',
            'var(--theme-teal-600)',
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
    <Card className="bg-background-secondary transition-all duration-100 hover:shadow-lg border-none h-full rounded-xl">
      <div className="absolute inset-0 bg-gradient-to-br from-neutral-400/10 dark:from-slate-500/10 to-transparent pointer-events-none" />
      <CardHeader className="p-6 relative">
        <div className="flex justify-between items-start w-full">
          {header}
          {showLegend && (
            <div className="flex flex-wrap justify-end max-w-[50%] gap-2">
              {availableKeys.map((key) => (
                <div
                  key={key}
                  className="flex items-center gap-2 px-3 py-1 rounded-full bg-background backdrop-blur-sm"
                >
                  <div className="h-2 w-2 rounded-full" style={{ backgroundColor: colors[key] }} />
                  <span className="text-xs font-medium text-secondary whitespace-nowrap">
                    {formatSnakeCase(key)}
                  </span>
                </div>
              ))}
            </div>
          )}
        </div>
        {subheader && <div className="text-sm font-normal text-secondary mt-1">{subheader}</div>}
      </CardHeader>
      <CardContent className="relative py-2 pl-0">
        <ResponsiveContainer width="100%" height={height}>
          <BarChart
            data={chartData}
            margin={{ top: 20, right: 30, left: 0, bottom: 40 }}
            onMouseLeave={() => {}}
          >
            <CartesianGrid
              strokeDasharray="3 3"
              vertical={false}
              horizontal={true}
              stroke="rgba(255,255,255,0.4)"
              fillOpacity={0}
            />
            <XAxis
              dataKey="name"
              axisLine={false}
              tickLine={false}
              tick={({ x, y, payload }) => {
                const lines = payload.value.split('\n');
                return (
                  <g transform={`translate(${x},${y + 30})`}>
                    {lines.map((line: string, i: number) => (
                      <text
                        key={i}
                        x={0}
                        y={i * 15}
                        dy={0}
                        textAnchor="middle"
                        transform={`rotate(${xAxisProps?.angle ?? -45})`}
                        fill="#9ca3af"
                        fontSize={12}
                        fontWeight={400}
                      >
                        {line}
                      </text>
                    ))}
                  </g>
                );
              }}
              height={xAxisProps?.height ?? 80}
              interval={0}
            />
            <YAxis
              axisLine={false}
              tickLine={false}
              tick={{
                fill: '#9ca3af',
                fontSize: 12,
                fontWeight: 400,
              }}
              width={yAxisWidth}
              tickFormatter={(value) => formatNumber(value, { compact: true })}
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
                            backgroundColor: colors[entry.dataKey as string],
                          }}
                        />
                        <span className="text-xs font-medium">{entry.name}:</span>
                        <span className="text-xs text-muted-foreground">
                          {formatNumber(entry.value as number)}
                        </span>
                      </div>
                    ))}
                  </div>
                );
              }}
              cursor={{ fill: 'transparent' }}
            />
            {selectedKeys.map((key, index) => (
              <Bar
                key={key}
                dataKey={key}
                fill={colors[key] || customColors?.[index] || 'var(--theme-purple-600)'}
                radius={[16, 16, 16, 16]}
                barSize={10}
              />
            ))}
          </BarChart>
        </ResponsiveContainer>
      </CardContent>
    </Card>
  );
};
