import {
  LineChart,
  Gauge,
  BarChartBig,
  BarChartHorizontal,
  TableIcon,
  PieChart,
  HeartPulse,
  Sigma,
  Percent,
  Divide,
  Network,
  Minimize2,
  RectangleHorizontal,
  Maximize2,
  Ruler,
  LucideProps,
} from 'lucide-react';
import React from 'react';
import { DimensionSize, ChartConfigValue, DashboardItemType } from './types';

// Enums for type safety
export enum PercentileField {
  CALL_DURATION_PERCENTILE = 'call_duration_percentile',
  API_DURATION_MS = 'api_duration_ms',
  DURATION_SECONDS = 'duration_seconds',
}

export const DIMENSION_MAP: Partial<Record<DimensionSize, { w: number; h: number }>> = {
  small: { w: 3, h: 2 },
  medium: { w: 6, h: 5 },
  large: { w: 12, h: 6 },
};

export const CHART_TYPE_TO_ICON: Record<
  string,
  React.ForwardRefExoticComponent<Omit<LucideProps, 'ref'> & React.RefAttributes<SVGSVGElement>>
> = {
  graph: LineChart,
  stat: Gauge,
  line: LineChart,
  column: BarChartBig,
  bar: BarChartHorizontal,
  distribution_table: TableIcon,
  pie: PieChart,
  system_health: HeartPulse,
  total: Sigma,
  percentage: Percent,
  average: Divide,
  percentile: Network,
  small: Minimize2,
  medium: RectangleHorizontal,
  large: Maximize2,
  custom: Ruler,
};

export const DEFAULT_FIELD_VALUE: ChartConfigValue = { primaryValue: '', secondaryValue: '' };
