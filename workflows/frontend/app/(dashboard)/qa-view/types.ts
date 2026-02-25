import { LucideIcon } from 'lucide-react';

/**
 * QA Flag types enum
 */
export enum QAFlagType {
  HALLUCINATIONS = 'hallucinations',
  HIGH_LATENCY = 'high_latency',
  POOR_PERFORMANCE = 'poor_performance',
  DWR_UNRESOLVED = 'dwr_unresolved',
}

/**
 * Flag configuration for display and styling
 */
export interface QAFlagConfig {
  id: QAFlagType;
  label: string;
  icon: LucideIcon;
  color: 'red' | 'orange' | 'purple' | 'yellow' | 'blue';
  tooltip: string;
}

export interface QADashboardViewResponse {
  dashboard_view_id: string;
  name: string;
  ticket_medium: string;
}

export interface QAMetric {
  count: number;
  percentage: number;
}

export interface QAMetricsResponse {
  metrics: {
    hallucinations: QAMetric;
    dwr_unresolved: QAMetric;
    poor_performance: QAMetric;
    high_latency: QAMetric;
  };
  total_tickets: number;
}
