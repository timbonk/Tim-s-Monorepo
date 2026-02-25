import { DashboardChart } from '@/app/utils/charts';

interface FieldConfig {
  [key: string]: string[];
}

interface SecondaryFieldConfig {
  all?: FieldConfig;
  [key: string]: FieldConfig | undefined;
}

interface ChartFiltersConfig {
  [key: string]: string[];
}

interface BaseChartDetailConfig {
  is_show_prior_period_toggle: boolean;
  is_show_legend_toggle: boolean;
  chart_filters: ChartFiltersConfig; // Can be an empty object
}

export interface GraphChartDetailConfig extends BaseChartDetailConfig {
  metric_types?: string[]; // Optional as seen in pie, distribution_table if they were to use this
  primary_field?: FieldConfig;
  secondary_field?: SecondaryFieldConfig | {}; // Can be an empty object
}

export interface StatChartDetailConfig extends BaseChartDetailConfig {
  primary_field?: FieldConfig;
  secondary_field?: SecondaryFieldConfig | {}; // Can be an empty object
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
  DashboardChart.TOTAL,
  DashboardChart.PERCENTAGE,
  DashboardChart.AVERAGE,
  'percentile',
  'system_health',
] as const;
export type StatType = (typeof StatTypes)[number];
export type ChartType = GraphType | StatType;
export const Percentiles = [DashboardChart.P50, DashboardChart.P90, DashboardChart.P95] as const;
export type Percentile = (typeof Percentiles)[number];

export type ChartFormData = {
  chart_types: string[];
  graph_types: string[];
  stat_types: string[];
  percentiles: string[];
} & {
  [key in GraphType]: GraphChartDetailConfig;
} & {
  [key in StatType]: StatChartDetailConfig;
};
