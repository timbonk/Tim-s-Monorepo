import { logger } from 'src/logger.js';
import * as Util from 'src/util/index.js';
import { jobsRequest } from '../utils.js';
import { JobQueuedResponseSchema } from '../schemas.js';
import type { JobQueuedResponseIface } from '../schemas.js';
import type { PolicyUpdateRequestIface, AgentPolicyIface } from './types.js';

const mapPolicy = (policy: AgentPolicyIface): Record<string, unknown> => ({
  id: policy.id,
  has_policy_changes: policy.hasPolicyChanges,
  scenarios: policy.scenarios,
  supporting_docs: policy.supportingDocs,
  rules: policy.rules,
  brand: policy.brand,
  overrides: policy.overrides,
  diffs: policy.diffs.map((d) => ({
    old_block_ids: d.oldBlockIds,
    new_block_ids: d.newBlockIds,
    new_markdown: d.newMarkdown,
    file: d.file,
    folder: d.folder,
  })),
  new_imports: policy.newImports.map((i) => ({
    name: i.name,
    kind: i.kind,
    markdown: i.markdown,
  })),
});

export const updatePolicy = async (
  request: PolicyUpdateRequestIface,
): Promise<JobQueuedResponseIface> => {
  const body = {
    agent_id: request.agentId,
    org_id: request.orgId,
    org_name: request.orgName,
    agent_type: request.agentType,
    current_system_prompt: request.currentSystemPrompt,
    old_policy: mapPolicy(request.oldPolicy),
    new_policy: mapPolicy(request.newPolicy),
    variable_store_schema: request.variableStoreSchema,
    actions: request.actions,
    executable_code_blocks: request.executableCodeBlocks,
    transfer_reasons: request.transferReasons,
    sectional_config_enabled: request.sectionalConfigEnabled,
  };

  const { ok, status, rawData } = await jobsRequest({
    path: '/update_policy',
    method: 'POST',
    body,
  });

  if (!ok) {
    logger.error(
      `Failed to queue policy update for agent: ${request.agentId}, status: ${status}, response: ${rawData}`,
    );
    throw new Error(`Failed to queue policy update: ${rawData}`);
  }

  logger.info(`Queued policy update for agent: ${request.agentId}`);
  const json = Util.Json.parseJsonResponse(rawData, 'update_policy');
  return JobQueuedResponseSchema.parse(json);
};
