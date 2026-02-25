import { describe, it, expect, beforeEach } from 'vitest';
import { mockFetch, mockOkResponse, getRequestBody, setupJobsMocks } from '../testing.js';

describe('git-sync', () => {
  beforeEach(() => setupJobsMocks(mockFetch));

  describe('syncTeamToGit', () => {
    it('sends required fields and optional commitMessage', async () => {
      mockFetch.mockResolvedValueOnce(mockOkResponse({ job_id: 'j-sync' }));

      const { syncTeamToGit } = await import('./git-sync.js');
      await syncTeamToGit({
        teamId: 'team-1',
        orgId: 'org-1',
        repoCloneUrl: 'https://github.com/org/repo.git',
        commitMessage: 'sync update',
      });

      const body = getRequestBody();
      expect(body.team_id).toBe('team-1');
      expect(body.repo_clone_url).toBe('https://github.com/org/repo.git');
      expect(body.commit_message).toBe('sync update');
    });

    it('omits optional fields when not provided', async () => {
      mockFetch.mockResolvedValueOnce(mockOkResponse({ job_id: 'j-sync2' }));

      const { syncTeamToGit } = await import('./git-sync.js');
      await syncTeamToGit({
        teamId: 'team-1',
        orgId: 'org-1',
        repoCloneUrl: 'https://github.com/org/repo.git',
      });

      const body = getRequestBody();
      expect(body.commit_message).toBeUndefined();
      expect(body.installation_id_secret_name).toBeUndefined();
    });
  });

  describe('incrementalSyncToGit', () => {
    it('sends resources in the body', async () => {
      mockFetch.mockResolvedValueOnce(mockOkResponse({ job_id: 'j-inc' }));

      const { incrementalSyncToGit } = await import('./git-sync.js');
      await incrementalSyncToGit({
        teamId: 'team-1',
        orgId: 'org-1',
        repoCloneUrl: 'https://github.com/org/repo.git',
        resources: [{ type: 'agent', id: 'a1' }],
      });

      const body = getRequestBody();
      expect(body.resources).toEqual([{ type: 'agent', id: 'a1' }]);
    });
  });

  describe('importFromGit', () => {
    it('sends correct payload with defaults', async () => {
      mockFetch.mockResolvedValueOnce(mockOkResponse({ job_id: 'j-import' }));

      const { importFromGit } = await import('./git-sync.js');
      await importFromGit({
        repositoryName: 'my-repo',
        repositoryId: 'repo-123',
        cloneUrl: 'https://github.com/org/my-repo.git',
        orgId: 'org-1',
      });

      const body = getRequestBody();
      expect(body.repository_name).toBe('my-repo');
      expect(body.repository_id).toBe('repo-123');
      expect(body.branch_name).toBe('main');
      expect(body.commit_id).toBe('HEAD');
      expect(body.clone_url).toBe('https://github.com/org/my-repo.git');
    });

    it('uses provided branchName', async () => {
      mockFetch.mockResolvedValueOnce(mockOkResponse({ job_id: 'j-import2' }));

      const { importFromGit } = await import('./git-sync.js');
      await importFromGit({
        repositoryName: 'repo',
        repositoryId: 'id',
        cloneUrl: 'https://example.com/repo.git',
        orgId: 'org-1',
        branchName: 'develop',
      });

      const body = getRequestBody();
      expect(body.branch_name).toBe('develop');
    });
  });
});
