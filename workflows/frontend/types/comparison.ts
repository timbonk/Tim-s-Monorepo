/**
 * Type definitions for agent version comparison functionality
 * Used across dashboard charts when comparing metrics between two agent versions
 */

import { ChartMetric, DataPoint, ChartOnClickParams } from '@/app/utils/charts/types';

/**
 * Comparison data structure for line charts
 * Contains series data for secondary agent version
 */
export interface ComparisonLineChartSeries {
  name: string;
  data: Array<{
    label: number | string;
    value: number;
  }>;
}

/**
 * Full comparison response data for line charts
 */
export interface ComparisonLineChartData {
  chart_data: ComparisonLineChartSeries[];
  metrics?: ChartMetric[];
}

/**
 * Comparison data for bar/column charts
 * Represents aggregated data points for comparison version
 */
export interface ComparisonBarChartSeries {
  name?: string;
  label?: string;
  data: DataPoint[];
}

/**
 * Full comparison response data for bar/column charts
 */
export interface ComparisonBarChartData {
  chart_data: ComparisonBarChartSeries[];
  metrics?: ChartMetric[];
}

/**
 * Comparison data for pie charts
 */
export interface ComparisonPieChartData {
  chart_data: DataPoint[];
  metrics?: ChartMetric[];
}

/**
 * Union type for all comparison data formats
 * Allows components to accept any comparison data structure
 */
export type ComparisonChartData =
  | ComparisonLineChartData
  | ComparisonBarChartData
  | ComparisonPieChartData;

/**
 * Event handler types for chart interactions
 */

/**
 * Data passed to legend click handlers
 */
export interface LegendClickData {
  intents?: string[];
  sub_intents?: string[];
  __legend_key__?: string;
  __remaining_after_click__?: number;
}

/**
 * Data passed to bar click handlers
 */
export interface BarClickData {
  activePayload?: Array<{
    payload: Record<string, unknown>;
  }>;
}

/**
 * Data passed to intent drilldown handlers
 */
export interface IntentsDrilldownClickData {
  intents?: string[];
  sub_intents?: string[];
  __legend_key__?: string;
  time_range?: {
    timezone: string;
    start_time: number;
    end_time: number;
  };
}

/**
 * Experiment version data structure
 */
export interface ExperimentVersion {
  agent_template_id: string;
  role: string;
  agent_id: string;
  traffic_percentage: number;
}
