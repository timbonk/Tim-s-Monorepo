import { logger } from 'src/logger.js';
import * as Util from 'src/util/index.js';
import { jobsRequest } from '../utils.js';
import { JobQueuedResponseSchema } from '../schemas.js';
import type { JobQueuedResponseIface } from '../schemas.js';
import type {
  SyncTeamToGitArgsIface,
  IncrementalSyncToGitArgsIface,
  ImportFromGitArgsIface,
} from './types.js';

export const syncTeamToGit = async (
  args: SyncTeamToGitArgsIface,
): Promise<JobQueuedResponseIface> => {
  const body: Record<string, unknown> = {
    team_id: args.teamId,
    org_id: args.orgId,
    repo_clone_url: args.repoCloneUrl,
  };
  if (args.commitMessage != null) body['commit_message'] = args.commitMessage;
  if (args.installationIdSecretName != null)
    body['installation_id_secret_name'] = args.installationIdSecretName;

  logger.info(`Sending git sync request for team ${args.teamId}`);

  const { ok, status, rawData } = await jobsRequest({
    path: '/git_sync/sync',
    method: 'POST',
    body,
  });

  if (!ok) {
    logger.error(`Failed to queue git sync: ${status}, response: ${rawData}`);
    throw new Error(`Failed to queue git sync: ${rawData}`);
  }

  const json = Util.Json.parseJsonResponse(rawData, 'sync_team_to_git');
  logger.info(`Successfully queued git sync job for team ${args.teamId}`);
  return JobQueuedResponseSchema.parse(json);
};

export const incrementalSyncToGit = async (
  args: IncrementalSyncToGitArgsIface,
): Promise<JobQueuedResponseIface> => {
  const body: Record<string, unknown> = {
    team_id: args.teamId,
    org_id: args.orgId,
    repo_clone_url: args.repoCloneUrl,
    resources: args.resources,
  };
  if (args.commitMessage != null) body['commit_message'] = args.commitMessage;
  if (args.installationIdSecretName != null)
    body['installation_id_secret_name'] = args.installationIdSecretName;

  logger.info(
    `Sending incremental git sync request for team ${args.teamId} with ${args.resources.length} resource(s)`,
  );

  const { ok, status, rawData } = await jobsRequest({
    path: '/git_sync/incremental',
    method: 'POST',
    body,
  });

  if (!ok) {
    logger.error(`Failed to queue incremental git sync: ${status}, response: ${rawData}`);
    throw new Error(`Failed to queue incremental git sync: ${rawData}`);
  }

  const json = Util.Json.parseJsonResponse(rawData, 'incremental_sync_to_git');
  logger.info(`Successfully queued incremental git sync job for team ${args.teamId}`);
  return JobQueuedResponseSchema.parse(json);
};

export const importFromGit = async (
  args: ImportFromGitArgsIface,
): Promise<JobQueuedResponseIface> => {
  const body: Record<string, unknown> = {
    repository_name: args.repositoryName,
    repository_id: args.repositoryId,
    branch_name: args.branchName ?? 'main',
    commit_id: 'HEAD',
    clone_url: args.cloneUrl,
    org_id: args.orgId,
  };
  if (args.installationIdSecretName != null)
    body['installation_id_secret_name'] = args.installationIdSecretName;

  logger.info(`Submitting git import job for ${args.repositoryName}`);

  const { ok, status, rawData } = await jobsRequest({
    path: '/git-build-commit',
    method: 'POST',
    body,
  });

  if (!ok) {
    logger.error(`Failed to queue git import: ${status}, response: ${rawData}`);
    throw new Error(`Failed to queue git import: ${rawData}`);
  }

  const json = Util.Json.parseJsonResponse(rawData, 'import_from_git');
  const data = JobQueuedResponseSchema.parse(json);
  logger.info(
    `Successfully queued git import job for ${args.repositoryName}, job_id=${data.job_id}`,
  );
  return data;
};
