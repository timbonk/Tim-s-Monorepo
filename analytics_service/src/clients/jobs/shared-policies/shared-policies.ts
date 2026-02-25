import { logger } from 'src/logger.js';
import * as Util from 'src/util/index.js';
import { jobsRequest } from '../utils.js';
import { JobQueuedResponseSchema } from '../schemas.js';
import type { JobQueuedResponseIface } from '../schemas.js';
import type { PublishSharedPolicyArgsIface } from './types.js';

export const publishSharedPolicy = async (
  args: PublishSharedPolicyArgsIface,
): Promise<JobQueuedResponseIface> => {
  const { ok, status, rawData } = await jobsRequest({
    path: '/shared_policies/publish_compute',
    method: 'POST',
    body: {
      template_id: args.templateId,
      version_id: args.versionId,
      org_id: args.orgId,
      policy_type: args.policyType,
      blocks_snapshot: args.blocksSnapshot,
      runtime_condition_expr: args.runtimeConditionExpr ?? '',
    },
  });

  if (!ok) {
    logger.error(`Failed to queue publish compute: ${status}, resp: ${rawData}`);
    throw new Error('Failed to queue publish compute');
  }

  const json = Util.Json.parseJsonResponse(rawData, 'publish_shared_policy');
  logger.info(`Queued publish compute for version ${args.versionId}`);
  return JobQueuedResponseSchema.parse(json);
};
