export interface SyncTeamToGitArgsIface {
  teamId: string;
  orgId: string;
  repoCloneUrl: string;
  commitMessage?: string;
  installationIdSecretName?: string;
}

export interface IncrementalSyncToGitArgsIface {
  teamId: string;
  orgId: string;
  repoCloneUrl: string;
  resources: Record<string, unknown>[];
  commitMessage?: string;
  installationIdSecretName?: string;
}

export interface ImportFromGitArgsIface {
  repositoryName: string;
  repositoryId: string;
  cloneUrl: string;
  orgId: string;
  branchName?: string;
  installationIdSecretName?: string;
}
