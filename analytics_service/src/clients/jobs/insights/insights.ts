import { z } from 'zod';
import { logger } from 'src/logger.js';
import * as Util from 'src/util/index.js';
import { jobsRequest } from '../utils.js';
import { JobQueuedResponseSchema } from '../schemas.js';
import type { JobQueuedResponseIface } from '../schemas.js';
import type { CreateInsightRunArgsIface, InsightsPreviewArgsIface } from './types.js';

export const createInsightRun = async (
  args: CreateInsightRunArgsIface,
): Promise<JobQueuedResponseIface> => {
  const body: Record<string, unknown> = {
    id: args.id,
    org_id: args.orgId,
    name: args.name,
    description: args.description,
    ticket_medium: args.ticketMedium,
    sample_size: args.sampleSize,
    run_period: args.runPeriod,
    summarization_prompt: args.summarizationPrompt,
    objective: args.objective,
    is_amazon_connect: args.isAmazonConnect ?? false,
  };
  if (args.ticketFilterConfig != null) body['ticket_filter_config'] = args.ticketFilterConfig;
  if (args.orgIdToSubmit != null) body['org_id_to_submit'] = args.orgIdToSubmit;
  if (args.clusterConfig != null) body['cluster_config'] = args.clusterConfig;
  if (args.agentTemplateId != null) body['agent_template_id'] = args.agentTemplateId;
  if (args.startDateOverride != null) body['start_date_override'] = args.startDateOverride;

  const { ok, status, rawData } = await jobsRequest({
    path: '/insights/run',
    method: 'POST',
    body,
  });

  if (!ok) {
    logger.error(`Failed to queue insight run: ${status}, resp: ${rawData}`);
    throw new Error('Failed to queue insight run');
  }

  const json = Util.Json.parseJsonResponse(rawData, 'create_insight_run');
  return JobQueuedResponseSchema.parse(json);
};

export const postInsightsPreview = async (
  args: InsightsPreviewArgsIface,
): Promise<Record<string, unknown>> => {
  // This endpoint runs synchronously (blocks until LLM computation finishes),
  // so we need a much longer timeout than the default 10s.
  const { ok, status, rawData } = await jobsRequest({
    path: '/insights/preview',
    method: 'POST',
    timeout: 5 * 60_000,
    body: {
      org_id: args.orgId,
      run_id: args.runId,
      insight_id: args.insightId,
      ticket_medium: args.ticketMedium,
      summarization_prompt: args.summarizationPrompt,
      objective: args.objective,
      improvement_direction: args.improvementDirection,
      cluster_config: args.clusterConfig,
      ticket_ids: args.ticketIds,
      intent: args.intent,
      sub_intents: args.subIntents,
      is_amazon_connect: args.isAmazonConnect,
    },
  });

  if (!ok) {
    logger.error(`Failed insights preview: ${status}, ${rawData}`);
    throw new Error('Failed insights preview');
  }

  // TODO: Add Zod schema for insights preview response (items, ticket_statistics, etc.)
  // Response shape is complex and variable — using z.record as a baseline for now
  const json = Util.Json.parseJsonResponse(rawData, 'insights_preview');
  return z.record(z.string(), z.any()).parse(json);
};
