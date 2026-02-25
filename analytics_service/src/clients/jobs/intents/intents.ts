import { logger } from 'src/logger.js';
import * as Util from 'src/util/index.js';
import { jobsRequest } from '../utils.js';
import { JobQueuedResponseSchema } from '../schemas.js';
import type { JobQueuedResponseIface } from '../schemas.js';
import type { GenerateSubintentsArgsIface } from './types.js';

export const generateSubintents = async (
  args: GenerateSubintentsArgsIface,
): Promise<JobQueuedResponseIface> => {
  const { ok, status, rawData } = await jobsRequest({
    path: '/intents/generate',
    method: 'POST',
    body: {
      org_id: args.orgId,
      ticket_medium: args.ticketMedium,
      level: args.level,
      days_back: args.daysBack,
      sample_limit: args.sampleLimit,
      min_cluster_fraction: args.minClusterFraction,
      max_children_per_node: args.maxChildrenPerNode,
    },
  });

  if (!ok) {
    logger.error(`Failed to queue intents generate: ${status}, resp: ${rawData}`);
    throw new Error('Failed to queue intents generate');
  }

  const json = Util.Json.parseJsonResponse(rawData, 'generate_subintents');
  return JobQueuedResponseSchema.parse(json);
};
