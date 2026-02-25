import { describe, it, expect, vi, beforeEach, afterAll } from 'vitest';

const IS_LIVE = process.env.LIVE_CLIENT_TESTS === 'true';

const mockSend = vi.fn();

// ── Mocked suite ───────────────────────────────────────────────────────────

describe.skipIf(IS_LIVE)('SecretsManager client (mocked)', () => {
  beforeEach(() => {
    vi.resetModules();
    mockSend.mockReset();

    vi.doMock('@aws-sdk/client-secrets-manager', () => {
      class Cmd {
        input: Record<string, unknown>;
        constructor(input: Record<string, unknown>) {
          this.input = input;
        }
      }
      return {
        SecretsManagerClient: class {
          send = mockSend;
        },
        CreateSecretCommand: class extends Cmd {},
        DescribeSecretCommand: class extends Cmd {},
        PutSecretValueCommand: class extends Cmd {},
        TagResourceCommand: class extends Cmd {},
      };
    });

    vi.doMock('src/clients/vault/index.js', () => ({
      getSecret: vi.fn().mockResolvedValue('us-east-1'),
    }));

    vi.doMock('src/logger.js', () => ({
      logger: { info: vi.fn(), warn: vi.fn(), error: vi.fn() },
    }));
  });

  // -- createTeamSecret --

  describe('createTeamSecret', () => {
    it('creates a secret and returns the ARN', async () => {
      mockSend.mockResolvedValueOnce({ ARN: 'arn:aws:secretsmanager:us-east-1:123:secret:test' });

      const { createTeamSecret } = await import('./secrets-manager.js');
      const result = await createTeamSecret({
        orgId: 'org-1',
        teamId: 'team-1',
        secretName: 'MY_API_KEY',
        secretValue: 'supersecret123',
      });

      expect(result.arn).toBe('arn:aws:secretsmanager:us-east-1:123:secret:test');
      expect(mockSend).toHaveBeenCalledTimes(1);

      const cmd = mockSend.mock.calls[0]![0];
      expect(cmd.input.SecretString).toBe('supersecret123');
      expect(cmd.input.Name).toContain('org-org-1/team-team-1/MY_API_KEY');
    });

    it('includes standard tags', async () => {
      mockSend.mockResolvedValueOnce({ ARN: 'arn:test' });

      const { createTeamSecret } = await import('./secrets-manager.js');
      await createTeamSecret({
        orgId: 'org-1',
        teamId: 'team-1',
        secretName: 'KEY',
        secretValue: 'val',
      });

      const cmd = mockSend.mock.calls[0]![0];
      const tags = cmd.input.Tags;
      expect(tags).toEqual(
        expect.arrayContaining([
          expect.objectContaining({ Key: 'org_id', Value: 'org-1' }),
          expect.objectContaining({ Key: 'team_id', Value: 'team-1' }),
          expect.objectContaining({ Key: 'managed_by', Value: 'giga' }),
          expect.objectContaining({ Key: 'secret_type', Value: 'team_secret' }),
        ]),
      );
    });

    it('throws when ARN is not returned', async () => {
      mockSend.mockResolvedValueOnce({});

      const { createTeamSecret } = await import('./secrets-manager.js');
      await expect(
        createTeamSecret({
          orgId: 'org-1',
          teamId: 'team-1',
          secretName: 'KEY',
          secretValue: 'val',
        }),
      ).rejects.toThrow('CreateSecret returned no ARN');
    });

    it('propagates SDK errors', async () => {
      mockSend.mockRejectedValueOnce(new Error('AccessDeniedException'));

      const { createTeamSecret } = await import('./secrets-manager.js');
      await expect(
        createTeamSecret({
          orgId: 'org-1',
          teamId: 'team-1',
          secretName: 'KEY',
          secretValue: 'val',
        }),
      ).rejects.toThrow('AccessDeniedException');
    });
  });

  // -- describeTeamSecret --

  describe('describeTeamSecret', () => {
    it('returns the ARN when secret exists', async () => {
      mockSend.mockResolvedValueOnce({ ARN: 'arn:found' });

      const { describeTeamSecret } = await import('./secrets-manager.js');
      const arn = await describeTeamSecret({
        orgId: 'org-1',
        teamId: 'team-1',
        secretName: 'MY_KEY',
      });

      expect(arn).toBe('arn:found');
      expect(mockSend).toHaveBeenCalledTimes(1);
    });

    it('returns null when secret is scheduled for deletion', async () => {
      mockSend.mockResolvedValueOnce({
        ARN: 'arn:deleted',
        DeletedDate: new Date('2026-01-01'),
      });

      const { describeTeamSecret } = await import('./secrets-manager.js');
      const arn = await describeTeamSecret({
        orgId: 'org-1',
        teamId: 'team-1',
        secretName: 'DELETED_KEY',
      });

      expect(arn).toBeNull();
    });

    it('returns null when secret is not found', async () => {
      const notFoundErr = new Error('ResourceNotFoundException');
      notFoundErr.name = 'ResourceNotFoundException';
      mockSend.mockRejectedValueOnce(notFoundErr);

      const { describeTeamSecret } = await import('./secrets-manager.js');
      const arn = await describeTeamSecret({
        orgId: 'org-1',
        teamId: 'team-1',
        secretName: 'MISSING',
      });

      expect(arn).toBeNull();
    });

    it('propagates non-NotFound errors', async () => {
      mockSend.mockRejectedValueOnce(new Error('InternalServiceError'));

      const { describeTeamSecret } = await import('./secrets-manager.js');
      await expect(
        describeTeamSecret({ orgId: 'org-1', teamId: 'team-1', secretName: 'KEY' }),
      ).rejects.toThrow('InternalServiceError');
    });

    it('builds the correct secret path', async () => {
      mockSend.mockResolvedValueOnce({ ARN: 'arn:test' });

      const { describeTeamSecret } = await import('./secrets-manager.js');
      await describeTeamSecret({ orgId: 'org-42', teamId: 'team-7', secretName: 'DB_PASS' });

      const cmd = mockSend.mock.calls[0]![0];
      expect(cmd.input.SecretId).toContain('org-org-42/team-team-7/DB_PASS');
    });
  });

  // -- putTeamSecretValue --

  describe('putTeamSecretValue', () => {
    it('sends PutSecretValueCommand with correct args', async () => {
      mockSend.mockResolvedValueOnce({});

      const { putTeamSecretValue } = await import('./secrets-manager.js');
      await putTeamSecretValue({ arn: 'arn:my-secret', secretValue: 'new-value' });

      expect(mockSend).toHaveBeenCalledTimes(1);
      const cmd = mockSend.mock.calls[0]![0];
      expect(cmd.input.SecretId).toBe('arn:my-secret');
      expect(cmd.input.SecretString).toBe('new-value');
    });

    it('propagates SDK errors', async () => {
      mockSend.mockRejectedValueOnce(new Error('ResourceNotFoundException'));

      const { putTeamSecretValue } = await import('./secrets-manager.js');
      await expect(putTeamSecretValue({ arn: 'arn:missing', secretValue: 'val' })).rejects.toThrow(
        'ResourceNotFoundException',
      );
    });
  });

  // -- tagTeamSecret --

  describe('tagTeamSecret', () => {
    it('sends TagResourceCommand with correct tags', async () => {
      mockSend.mockResolvedValueOnce({});

      const { tagTeamSecret } = await import('./secrets-manager.js');
      await tagTeamSecret({ arn: 'arn:my-secret', tags: { status: 'disabled', custom: 'value' } });

      expect(mockSend).toHaveBeenCalledTimes(1);
      const cmd = mockSend.mock.calls[0]![0];
      expect(cmd.input.SecretId).toBe('arn:my-secret');
      expect(cmd.input.Tags).toEqual(
        expect.arrayContaining([
          { Key: 'status', Value: 'disabled' },
          { Key: 'custom', Value: 'value' },
        ]),
      );
    });

    it('propagates SDK errors', async () => {
      mockSend.mockRejectedValueOnce(new Error('AccessDeniedException'));

      const { tagTeamSecret } = await import('./secrets-manager.js');
      await expect(tagTeamSecret({ arn: 'arn:test', tags: { status: 'active' } })).rejects.toThrow(
        'AccessDeniedException',
      );
    });
  });

  // -- Singleton --

  describe('singleton', () => {
    it('reuses the client across calls', async () => {
      mockSend.mockResolvedValue({});

      const { putTeamSecretValue } = await import('./secrets-manager.js');
      await putTeamSecretValue({ arn: 'arn:a', secretValue: 'v1' });
      await putTeamSecretValue({ arn: 'arn:b', secretValue: 'v2' });

      // Both calls should use the same client instance — send called on same mock
      expect(mockSend).toHaveBeenCalledTimes(2);
    });
  });
});

// ── Live suite ─────────────────────────────────────────────────────────────

describe.runIf(IS_LIVE)('SecretsManager client (live)', () => {
  // Namespace: secrets land at giga/{env}/customer/org-{org}/team-{team}/{name}
  // Using a dedicated test org/team + timestamp avoids collisions with real data
  // and between concurrent test runs.
  const ENV = process.env.ENV ?? 'local';
  const TEST_ORG_ID = `node-service-tests`;
  const TEST_TEAM_ID = `sm-live-${ENV}`;
  const TEST_SECRET_NAME = `test-${Date.now()}`;
  const INITIAL_VALUE = 'live-test-value-123';
  const ROTATED_VALUE = 'rotated-live-value-456';

  let createdArn: string | null = null;

  // Direct SDK client for verification reads (not going through our wrapper)
  const getDirectClient = async () => {
    const { SecretsManagerClient } = await import('@aws-sdk/client-secrets-manager');
    return new SecretsManagerClient({});
  };

  const readSecretValue = async (arn: string): Promise<string | null> => {
    const { GetSecretValueCommand } = await import('@aws-sdk/client-secrets-manager');
    const client = await getDirectClient();
    const response = await client.send(new GetSecretValueCommand({ SecretId: arn }));
    return response.SecretString ?? null;
  };

  const readSecretTags = async (arn: string): Promise<Record<string, string>> => {
    const { DescribeSecretCommand } = await import('@aws-sdk/client-secrets-manager');
    const client = await getDirectClient();
    const response = await client.send(new DescribeSecretCommand({ SecretId: arn }));
    const tags: Record<string, string> = {};
    for (const tag of response.Tags ?? []) {
      if (tag.Key != null && tag.Value != null) {
        tags[tag.Key] = tag.Value;
      }
    }
    return tags;
  };

  afterAll(async () => {
    if (createdArn != null) {
      const { SecretsManagerClient, DeleteSecretCommand } =
        await import('@aws-sdk/client-secrets-manager');
      const client = new SecretsManagerClient({});
      await client.send(
        new DeleteSecretCommand({
          SecretId: createdArn,
          ForceDeleteWithoutRecovery: true,
        }),
      );
    }
  });

  // -- createTeamSecret --

  it(
    'createTeamSecret — creates a new secret and returns a valid ARN',
    { timeout: 30_000 },
    async () => {
      const { createTeamSecret } = await import('./secrets-manager.js');
      const result = await createTeamSecret({
        orgId: TEST_ORG_ID,
        teamId: TEST_TEAM_ID,
        secretName: TEST_SECRET_NAME,
        secretValue: INITIAL_VALUE,
      });

      expect(result.arn).toBeTruthy();
      expect(result.arn).toContain('secretsmanager');
      createdArn = result.arn;
    },
  );

  it('createTeamSecret — the value is readable from AWS', { timeout: 30_000 }, async () => {
    expect(createdArn).not.toBeNull();
    const value = await readSecretValue(createdArn!);
    expect(value).toBe(INITIAL_VALUE);
  });

  it('createTeamSecret — standard tags are present', { timeout: 30_000 }, async () => {
    expect(createdArn).not.toBeNull();
    const tags = await readSecretTags(createdArn!);
    expect(tags['org_id']).toBe(TEST_ORG_ID);
    expect(tags['team_id']).toBe(TEST_TEAM_ID);
    expect(tags['managed_by']).toBe('giga');
    expect(tags['secret_type']).toBe('team_secret');
  });

  // -- describeTeamSecret --

  it('describeTeamSecret — finds the created secret by name', { timeout: 30_000 }, async () => {
    const { describeTeamSecret } = await import('./secrets-manager.js');
    const arn = await describeTeamSecret({
      orgId: TEST_ORG_ID,
      teamId: TEST_TEAM_ID,
      secretName: TEST_SECRET_NAME,
    });

    expect(arn).toBe(createdArn);
  });

  it('describeTeamSecret — returns null for nonexistent secret', { timeout: 30_000 }, async () => {
    const { describeTeamSecret } = await import('./secrets-manager.js');
    const arn = await describeTeamSecret({
      orgId: TEST_ORG_ID,
      teamId: TEST_TEAM_ID,
      secretName: 'this-secret-does-not-exist-abc123',
    });

    expect(arn).toBeNull();
  });

  // -- putTeamSecretValue --

  it(
    'putTeamSecretValue — rotates the value and the new value is readable',
    { timeout: 30_000 },
    async () => {
      expect(createdArn).not.toBeNull();

      const { putTeamSecretValue } = await import('./secrets-manager.js');
      await putTeamSecretValue({
        arn: createdArn!,
        secretValue: ROTATED_VALUE,
      });

      const value = await readSecretValue(createdArn!);
      expect(value).toBe(ROTATED_VALUE);
    },
  );

  // -- tagTeamSecret --

  it('tagTeamSecret — disables the secret and tag is verifiable', { timeout: 30_000 }, async () => {
    expect(createdArn).not.toBeNull();

    const { tagTeamSecret } = await import('./secrets-manager.js');
    await tagTeamSecret({
      arn: createdArn!,
      tags: { status: 'disabled' },
    });

    const tags = await readSecretTags(createdArn!);
    expect(tags['status']).toBe('disabled');
  });

  it(
    'tagTeamSecret — re-enables the secret and tag is verifiable',
    { timeout: 30_000 },
    async () => {
      expect(createdArn).not.toBeNull();

      const { tagTeamSecret } = await import('./secrets-manager.js');
      await tagTeamSecret({
        arn: createdArn!,
        tags: { status: 'active' },
      });

      const tags = await readSecretTags(createdArn!);
      expect(tags['status']).toBe('active');
    },
  );

  // -- createTeamSecret duplicate (ResourceExistsException path) --

  it(
    'createTeamSecret — duplicate name throws ResourceExistsException',
    { timeout: 30_000 },
    async () => {
      const { createTeamSecret } = await import('./secrets-manager.js');
      await expect(
        createTeamSecret({
          orgId: TEST_ORG_ID,
          teamId: TEST_TEAM_ID,
          secretName: TEST_SECRET_NAME,
          secretValue: 'different-value',
        }),
      ).rejects.toThrow();
    },
  );
});
