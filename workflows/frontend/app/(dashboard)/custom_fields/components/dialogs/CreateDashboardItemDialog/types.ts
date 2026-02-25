import { LucideIcon } from 'lucide-react';
import { DashboardChart } from '@/app/utils/charts';

export type DimensionSize = 'small' | 'medium' | 'large' | 'custom';

export const DimensionSizes = ['small', 'medium', 'large', 'custom'] as const;

// Enums for type safety
export enum DashboardItemType {
  GRAPH = 'graph',
  STAT = 'stat',
}

export interface DashboardItemFormData {
  title: string;
  itemType: DashboardItemType;
  graphType?: GraphType;
  metricType?: StatType;
  percentileValue?: Percentile;
  percentageValue?: boolean; // For line charts: convert values to percentages
  dimensionSize: DimensionSize;
  position: { x: number; y: number; w: number; h: number };
}

export interface SelectionOption {
  value: string;
  label: string;
  icon: LucideIcon;
}

export interface ChartConfigValue {
  primaryValue: string;
  secondaryValue?: string;
}

export interface ChartBuilderState {
  primaryField: ChartConfigValue;
  secondaryField?: ChartConfigValue;
  nestedGroupBy?: string; // NEW: for second grouping in column charts
  additionalFilters?: ChartConfigValue[];
  metricTypes?: ChartConfigValue[];
  is_show_legend?: boolean;
  is_show_prior_period?: boolean;
}

export interface PercentileOption {
  value: NonNullable<DashboardItemFormData['percentileValue']>;
  label: string;
}

// Placeholder types from useMockChart
export interface ChartFormData {
  chart_types: string[];
  graph_types: string[];
  stat_types: string[];
  percentiles: string[];
}

export const GraphTypes = [
  DashboardChart.BAR,
  DashboardChart.PIE,
  DashboardChart.COLUMN,
  DashboardChart.LINE,
  DashboardChart.DISTRIBUTION_TABLE,
] as const;
export type GraphType = (typeof GraphTypes)[number];

export const StatTypes = [
  'system_health',
  DashboardChart.TOTAL,
  DashboardChart.PERCENTAGE,
  DashboardChart.AVERAGE,
  'percentile',
] as const;
export type StatType = (typeof StatTypes)[number];

export const Percentiles = [DashboardChart.P50, DashboardChart.P90, DashboardChart.P95] as const;
export type Percentile = (typeof Percentiles)[number];

export type ChartType = GraphType | StatType | Percentile; // Updated type to include Percentile

export interface GraphChartDetailConfig {
  primary_field?: Record<string, string[]>;
  secondary_field?: Record<string, any>;
  chart_filters: Record<string, string[]>;
  metric_types?: string[];
  is_show_legend_toggle?: boolean;
  is_show_prior_period_toggle?: boolean;
}

export interface StatChartDetailConfig {
  primary_field?: Record<string, string[]>;
  secondary_field?: Record<string, any>;
  chart_filters: Record<string, string[]>;
  metric_types?: string[];
  is_show_legend_toggle?: boolean;
  is_show_prior_period_toggle?: boolean;
}
