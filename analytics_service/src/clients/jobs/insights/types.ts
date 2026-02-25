export interface InsightClusterConfigIface {
  enabled: boolean;
}

export interface CreateInsightRunArgsIface {
  id: string;
  orgId: string;
  name: string;
  description: string;
  ticketMedium: string;
  sampleSize: number;
  runPeriod: 'daily' | 'weekly' | 'monthly';
  ticketFilterConfig?: Record<string, unknown>;
  orgIdToSubmit?: string;
  summarizationPrompt: string;
  isAmazonConnect?: boolean;
  objective: string;
  clusterConfig?: InsightClusterConfigIface;
  agentTemplateId?: string;
  startDateOverride?: string;
}

export interface InsightsPreviewArgsIface {
  orgId: string;
  runId: string;
  insightId: string;
  ticketMedium: string;
  summarizationPrompt: string;
  objective: string;
  improvementDirection: string;
  clusterConfig: Record<string, unknown>;
  ticketIds: string[];
  intent: string;
  subIntents: string[];
  isAmazonConnect: boolean;
}
