import { AlertCircle, Clock, Frown, X, LucideIcon } from 'lucide-react';
import {
  Sentiment,
  DWRResult,
  ResolutionStatus,
  HallucinationSeverity,
} from '@/app/(dashboard)/tickets/types';
import { QAFlagType, QAFlagConfig } from './types';

// Re-export for backward compatibility
export { QAFlagType };
export type { QAFlagConfig };

/**
 * Complete flag configuration for all QA flags
 * Note: HIGH_LATENCY shows metrics but doesn't have drilldown filtering yet
 */
export const QA_FLAG_CONFIGS: QAFlagConfig[] = [
  {
    id: QAFlagType.HALLUCINATIONS,
    label: 'Potential Hallucinations',
    icon: AlertCircle,
    color: 'red',
    tooltip: 'AI provided factually incorrect or potentially fabricated information',
  },
  {
    id: QAFlagType.DWR_UNRESOLVED,
    label: 'DWR Unresolved',
    icon: X,
    color: 'red',
    tooltip: "'Did We Resolve' = No (definitive unresolved)",
  },
  {
    id: QAFlagType.POOR_PERFORMANCE,
    label: 'Poor Performance',
    icon: Frown,
    color: 'orange',
    tooltip: 'Tickets with unhappy sentiment AND transferred/abandoned status',
  },
  {
    id: QAFlagType.HIGH_LATENCY,
    label: 'High Latency',
    icon: Clock,
    color: 'purple',
    tooltip: 'Agent response time exceeded acceptable limits (>2s) on atleast one turn',
  },
];

/**
 * Get flag configuration by ID
 */
export const getFlagConfig = (flagId: string): QAFlagConfig | undefined => {
  return QA_FLAG_CONFIGS.find((f) => f.id === flagId);
};

/**
 * Mapping of QA flag types to API filter configurations
 * This defines which Elasticsearch filters to apply when drilling down into each flag
 */
export const QA_FLAG_FILTER_MAPPING: Record<QAFlagType, Record<string, any>> = {
  [QAFlagType.HALLUCINATIONS]: {
    hallucination_severity: [HallucinationSeverity.HIGH],
  },
  [QAFlagType.DWR_UNRESOLVED]: {
    dwr_results: [DWRResult.NO],
  },
  [QAFlagType.POOR_PERFORMANCE]: {
    sentiments: [Sentiment.UNHAPPY],
    reasons: [ResolutionStatus.ABANDONED, ResolutionStatus.TRANSFERRED],
    use_sentiment_or_reasons: true, // Enable OR logic: unhappy OR abandoned OR transferred
  },
  [QAFlagType.HIGH_LATENCY]: {
    high_latency: true,
  },
};

/**
 * Mapping of QA flag types to dashboard chart titles
 * These titles must match exactly with backend chart titles in qa_dashboard_service.py
 */
export const QA_FLAG_TO_CHART_TITLE: Record<QAFlagType, string> = {
  [QAFlagType.DWR_UNRESOLVED]: 'DWR Unresolved Trend',
  [QAFlagType.HIGH_LATENCY]: 'High Latency Trend',
  [QAFlagType.HALLUCINATIONS]: 'Hallucination Severity Trend',
  [QAFlagType.POOR_PERFORMANCE]: 'Poor Performance Trend',
} as const;
