import { TicketMedium } from '@/app/(dashboard)/dashboard/types';
import { TicketCountResponse } from '@/app/(dashboard)/tickets/actions';
import { TimeRange } from '@/app/(dashboard)/dashboard/types';
import { ValueChangeDirection } from '@/lib/numbers/getValueChangeDirection';
import {
  ComparisonBarChartData,
  ComparisonPieChartData,
  ComparisonLineChartData,
} from '@/types/comparison';

export interface Metric {
  label: string;
  current: number;
  previous: number;
  change: number;
  trend: string;
}

export interface AggregationItem {
  name: string;
  value: number;
  timestamp?: number;
  // Extra fields for to toggle charts between count and percentage
  count: number;
  percentage: number;
  rate: number;
}

export interface StackedAggregationNestedItem {
  timestamp?: number | null;
  name: string;
  count: number;
  percentage: number;
}

export interface StackedAggregationItem extends AggregationItem {
  breakdown: StackedAggregationNestedItem[];
}

export interface AggregationResponse {
  histogram?: AggregationItem[] | null;
  current?: number;
  previous?: number;
  change_percentage?: number;
  label?: string;
  statistics?: {
    metrics: Metric[];
  };
  metrics?: Metric[];
  total?: number;
}

export enum DistributionTableType {
  AGENTS = 'agents',
  TICKET_TYPES = 'ticket_types',
  TAGS = 'tags',
}

// LINE CHARTS
export interface SeriesData {
  timestamp: number;
  value: number | string;
}

export interface SeriesItems {
  name: string;
  data: SeriesData[];
  current: number;
  previous: number;
  change: number;
  trend: string;
}

export interface SeriesResponse {
  histogram: SeriesItems[];
  statistics: {
    metrics: Metric[];
  };
}

// PIE CHARTS
export interface PieItem {
  name: string;
  value: number;
  percentage: number;
}

export interface PieResponse {
  distribution: PieItem[];
  statistics: {
    metrics: Metric[];
  };
}

// STACKED BAR CHARTS
export interface StackedBarResponse {
  histogram: StackedAggregationItem[];
  statistics: {
    metrics: Metric[];
  };
}

// SINGLE STACKED BAR
export interface SingeStackedBarMetric {
  name: string;
  count: number;
  percentage: number;
  previous_percentage: number;
  percentage_change: number;
  trend: string;
}

export interface SingleStackedBarResponse {
  current_count: number;
  previous_count: number;
  metrics: SingeStackedBarMetric[];
}

// BAR CHARTS
export interface MultiBarResponse {
  series: {
    name: string;
    values: number[];
  };
  xAxis: string;
}

// STACKED BAR CHARTS
export interface ChartsResponse {
  tickets_over_time?: StackedBarResponse;
  transfer_rate_by_distribution_ticket_types?: StackedBarResponse;
  transfer_rate_by_distribution_agents?: StackedBarResponse;
  transfer_rate_by_distribution_tags?: StackedBarResponse;
  distribution_table_ticket_types?: SingleStackedBarResponse;
  distribution_table_agents?: SingleStackedBarResponse;
  distribution_table_tags?: SingleStackedBarResponse;
  sentiment_analysis?: PieResponse;
  resolution_time_histogram?: SeriesResponse;
  sentiment_by_distribution_tags?: StackedBarResponse;
  [key: string]: any; // Allow for additional charts that might be added in the future
}

export interface StatsResponse {
  live_ticket_count?: TicketCountResponse;
  transferred_ticket_count?: TicketCountResponse;
  resolved_ticket_count?: TicketCountResponse;
  sentiment_happy_neutral_tickets?: TicketCountResponse;
}

//
export interface OrgDashboardView {
  ticket_medium: TicketMedium;
  view_id: string;
  view_name: string;
}

// For convenient access in the app
export interface DashboardChartsData {
  charts?: ChartsResponse;
  stats?: StatsResponse;
  timezone?: string;
}

// New API Response

export interface ChartPosition {
  xPos: number;
  yPos: number;
  xSpan: number;
  ySpan: number;
}

export interface DataPoint {
  label: string | number; // string for most, number for MultiLineChartDataPoint timestamp
  value: number;
  on_click?: ChartOnClickParams; // Made optional to allow null or undefined
  color?: string | null;
  value_percentage?: number; // Optional, present in ColumnBarChartDataPoint (optional) and PieChartDataPoint (required)
  change?: number;
}

export interface DistributionTableDataPoint extends DataPoint {
  previous_value: number;
}

export interface ChartMetric {
  label: string;
  value: number;
  previous_value: number;
  change: string | number;
  trend: 'up' | 'down';
  color?: string;
  unit: string;
  value_percentage?: number;
  previous_value_percentage?: number;
  versions?: number[];
}

// Unified OnClick Params Type
export interface ChartOnClickParams {
  status?: string | string[];
  time_range?: TimeRange;
  tag?: string;
  sentiment?: string;
  agent_name?: string;
  timestamp?: number;
  versions?: number[];
  intents?: string[];
  sub_intents?: string[];
  // Add other potential on_click properties here if any
}

// --- Base Chart ---
export interface BaseChart {
  id: string;
  title: string;
  position: ChartPosition;
}

export enum MetricChartDataUnit {
  COUNT = 'count',
  PERCENTAGE = 'percentage',
  DURATION = 'duration',
  MILLISECONDS = 'milliseconds',
}

// --- Metric Chart ---
export interface MetricChartData {
  label: string;
  value: number;
  previous_value: number;
  unit: MetricChartDataUnit;
  trend: ValueChangeDirection;
  on_click: ChartOnClickParams;
  change_percentage: number;
  timezone?: string;
  comparison_data?: MetricChartData[];
  versions?: number[];
}

export interface PercentageChart extends BaseChart {
  type: DashboardChart.PERCENTAGE;
  data: MetricChartData;
  comparison_data?: MetricChartData[];
}

export interface TotalChart extends BaseChart {
  type: DashboardChart.TOTAL;
  is_show_legend: boolean;
  data: MetricChartData;
  comparison_data?: MetricChartData[];
}

export interface AverageChart extends BaseChart {
  type: DashboardChart.AVERAGE;
  data: MetricChartData;
  comparison_data?: MetricChartData[];
}

// Percentile charts use the same data structure as other metric charts
export interface PercentileChart extends BaseChart {
  type: DashboardChart.P50 | DashboardChart.P90 | DashboardChart.P95;
  data: MetricChartData;
  comparison_data?: MetricChartData[];
}

export interface ColumnBarChartSeries {
  name?: string; // For 'column' chart series e.g., "User Ended"
  label?: string; // For 'bar' chart series (representing a group) e.g., "Rates inquiry"
  value?: number;
  value_percentage?: number;
  on_click?: ChartOnClickParams | null;
  data: DataPoint[];
}

export enum BarChartYAxisType {
  PERCENTAGE = 'percentage',
  COUNT = 'count',
}

export interface ColumnBarChartData {
  chart_data: ColumnBarChartSeries[];
  timezone?: string;
  metrics?: ChartMetric[];
  y_axis?: BarChartYAxisType;
}

export interface ColumnBarChart extends BaseChart {
  type: DashboardChart.COLUMN | DashboardChart.BAR;
  is_show_legend: boolean;
  data: ColumnBarChartData;
  comparison_data?: ComparisonBarChartData[];
}

export interface PieChartData {
  chart_data: DataPoint[];
  metrics: ChartMetric[];
  timezone?: string;
}

export interface PieChart extends BaseChart {
  type: DashboardChart.PIE;
  is_show_legend: boolean;
  data: PieChartData;
  comparison_data?: ComparisonPieChartData[];
}

export interface MultiLineChartSeries {
  name: string;
  on_click: ChartOnClickParams;
  data: DataPoint[];
}

export enum MultiLineChartYAxisType {
  DURATION_MS = 'duration_ms',
  DURATION = 'duration',
  PERCENTAGE = 'percentage',
  PERCENTAGE_DECIMAL = 'percentage_decimal',
  COUNT = 'count',
}

export interface MultiLineChartData {
  chart_data: MultiLineChartSeries[];
  timezone: string;
  metrics: ChartMetric[];
  y_axis?: MultiLineChartYAxisType;
}

export interface MultiLineChart extends BaseChart {
  type: DashboardChart.LINE;
  is_show_legend: boolean;
  data: MultiLineChartData;
  comparison_data?: ComparisonLineChartData[];
}

export interface DistributionTableData {
  chart_data: DistributionTableDataPoint[];
  timezone: string;
}

export interface DistributionTableChart extends BaseChart {
  type: DashboardChart.DISTRIBUTION_TABLE;
  data: DistributionTableData;
  comparison_data?: DistributionTableData[];
}

export interface SystemHealthChart extends BaseChart {
  type: 'system_health';
}

export interface InsightsChartData extends MetricChartData {
  chart_data: {
    ticket_statistics: {
      total_examined: number;
      tickets_with_signal: number;
      percentage_with_signal: number;
    };
    items: {
      title: string;
      expected_improvement: number;
      description: string;
      ticket_ids: string[];
    }[];
  };
}

export interface InsightsChart extends BaseChart {
  type: DashboardChart.INSIGHTS;
  data: InsightsChartData;
}

// --- Chart Union ---
export type Chart =
  | PercentageChart
  | TotalChart
  | AverageChart
  | PercentileChart
  | ColumnBarChart
  | PieChart
  | MultiLineChart
  | DistributionTableChart
  | SystemHealthChart
  | InsightsChart;

export interface ChartFormat {
  id: string;
  title: string;
  chart_type: DashboardChart;
  metric_types: string[] | null;
  position_x: number;
  position_y: number;
  width: number;
  height: number;
  is_show_legend: boolean;
  is_show_prior_period: boolean;
  view: string;
  filters: Array<{
    id: number;
    field: string;
    values: string[];
    chart: string;
  }>;
}

// --- DashboardData ---
export interface DashboardData {
  id: string;
  name: string;
  updated_at: string;
  charts: Chart[];
  charts_format: ChartsFormat[];
}

export interface ChartFilter {
  id: number;
  field: string;
  values: string[]; // Fixed: should be string[] to match backend ArrayField
  chart: string;
}

export interface ChartsFormat {
  id: string;
  title: string;
  chart_type: DashboardChart; // Assuming DashboardChart enum is relevant here
  metric_types: string[] | null; // Fixed: should be nullable to match backend and prevent breaking changes
  optional?: Record<string, any> | null; // Generic optional config (e.g., {percentile: "p95"})
  position_x: number;
  position_y: number;
  width: number;
  height: number;
  is_show_legend: boolean;
  is_show_prior_period: boolean;
  view: string;
  filters: ChartFilter[];
}

export enum DashboardChart {
  PERCENTAGE = 'percentage',
  TOTAL = 'total',
  AVERAGE = 'average',
  P50 = 'p50',
  P90 = 'p90',
  P95 = 'p95',
  BAR = 'bar',
  COLUMN = 'column',
  LINE = 'line',
  PIE = 'pie',
  DISTRIBUTION_TABLE = 'distribution_table',
  INSIGHTS = 'insights',
  EXHAUSTIVE_CHECK = '_exhaustiveCheck',
}
