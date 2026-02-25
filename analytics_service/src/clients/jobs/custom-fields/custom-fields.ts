import { z } from 'zod';
import { logger } from 'src/logger.js';
import * as Util from 'src/util/index.js';
import { jobsRequest } from '../utils.js';
import { JobQueuedResponseSchema } from '../schemas.js';
import type { JobQueuedResponseIface } from '../schemas.js';
import type { BackfillCustomFieldArgsIface } from './types.js';

// Returns JobQueuedResponseIface for normal runs, or unstructured preview data for dry runs
export const backfillCustomField = async (
  args: BackfillCustomFieldArgsIface,
): Promise<JobQueuedResponseIface | Record<string, unknown>> => {
  const cf = args.customField;
  const customFieldPayload: Record<string, unknown> = {
    id: cf.id,
    name: cf.name,
    description: cf.description,
    field_type: cf.fieldType,
  };
  if (cf.options != null) customFieldPayload['options'] = cf.options;
  if (cf.examples != null) customFieldPayload['examples'] = cf.examples;
  if (cf.schema != null) customFieldPayload['schema'] = cf.schema;
  if (cf.isPremium != null) customFieldPayload['is_premium'] = cf.isPremium;
  if (cf.premiumSystemPrompt != null)
    customFieldPayload['premium_system_prompt'] = cf.premiumSystemPrompt;
  if (cf.premiumUserMessage != null)
    customFieldPayload['premium_user_message'] = cf.premiumUserMessage;
  if (cf.llmModelConfig != null) customFieldPayload['llm_model_config'] = cf.llmModelConfig;
  if (cf.isMessageLevel != null) customFieldPayload['is_message_level'] = cf.isMessageLevel;

  const body: Record<string, unknown> = {
    org_id: args.orgId,
    ticket_medium: args.ticketMedium,
    ticket_ids: args.ticketIds,
    custom_field: customFieldPayload,
    overwrite: args.overwrite ?? true,
    dry_run: args.dryRun ?? false,
  };
  if (args.idToIndex != null) body['id_to_index'] = args.idToIndex;
  if (args.ticketSetId != null) body['ticket_set_id'] = args.ticketSetId;

  logger.info(
    `Sending custom field backfill request for ${args.ticketIds.length} tickets (field: ${cf.id}, medium: ${args.ticketMedium})`,
  );

  const { ok, status, rawData } = await jobsRequest({
    path: '/custom_fields/backfill',
    method: 'POST',
    body,
  });

  if (!ok) {
    logger.error(`Failed to queue custom field backfill: ${status}, response: ${rawData}`);
    throw new Error(`Failed to queue custom field backfill: ${rawData}`);
  }

  const json = Util.Json.parseJsonResponse(rawData, 'backfill_custom_field');

  // Synchronous dry-run (no ticketSetId) returns preview data directly.
  // All other cases (normal mode, or dry-run with ticketSetId) spawn an async job.
  if (args.dryRun === true && args.ticketSetId == null) {
    // TODO: Add Zod schema for dry-run preview response shape
    logger.info('Custom field backfill dry run complete');
    return z.record(z.string(), z.any()).parse(json);
  }

  logger.info('Successfully queued custom field backfill job');
  return JobQueuedResponseSchema.parse(json);
};
