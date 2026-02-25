import {
  SecretsManagerClient,
  CreateSecretCommand,
  DeleteSecretCommand,
  DescribeSecretCommand,
  GetSecretValueCommand,
  PutSecretValueCommand,
  TagResourceCommand,
} from '@aws-sdk/client-secrets-manager';
import * as VaultClient from 'src/clients/vault/index.js';
import { ENVIRONMENT } from 'src/constants/Environment.js';
import { logger } from 'src/logger.js';

// -- Singleton --

interface SecretsManagerSingletonIface {
  client: SecretsManagerClient;
  region: string;
}

let singleton: SecretsManagerSingletonIface | null = null;

const getSingleton = async (): Promise<SecretsManagerSingletonIface> => {
  if (singleton != null) return singleton;
  const region = await VaultClient.getSecret('AWS_DEFAULT_REGION');
  singleton = { client: new SecretsManagerClient({ region }), region };
  return singleton;
};

// -- Helpers --

interface AwsTagIface {
  Key: string;
  Value: string;
}

const buildTeamSecretPath = (orgId: string, teamId: string, secretName: string): string =>
  `giga/${ENVIRONMENT}/customer/org-${orgId}/team-${teamId}/${secretName}`;

const buildTeamSecretTags = (orgId: string, teamId: string): AwsTagIface[] => [
  { Key: 'env', Value: ENVIRONMENT },
  { Key: 'org_id', Value: orgId },
  { Key: 'team_id', Value: teamId },
  { Key: 'managed_by', Value: 'giga' },
  { Key: 'secret_type', Value: 'team_secret' },
];

// -- Interfaces --

interface CreateTeamSecretArgsIface {
  orgId: string;
  teamId: string;
  secretName: string;
  secretValue: string;
}

interface CreateTeamSecretResultIface {
  arn: string;
}

interface DescribeTeamSecretArgsIface {
  orgId: string;
  teamId: string;
  secretName: string;
}

interface PutTeamSecretValueArgsIface {
  arn: string;
  secretValue: string;
}

interface GetTeamSecretValueArgsIface {
  arn: string;
}

interface DeleteTeamSecretArgsIface {
  arn: string;
}

interface TagTeamSecretArgsIface {
  arn: string;
  tags: Record<string, string>;
}

// -- Exported functions --

export const createTeamSecret = async (
  args: CreateTeamSecretArgsIface,
): Promise<CreateTeamSecretResultIface> => {
  const { client } = await getSingleton();
  const fullName = buildTeamSecretPath(args.orgId, args.teamId, args.secretName);
  const tags = buildTeamSecretTags(args.orgId, args.teamId);

  logger.info({ secretName: fullName }, 'SecretsManager createTeamSecret');
  const response = await client.send(
    new CreateSecretCommand({
      Name: fullName,
      SecretString: args.secretValue,
      Tags: tags,
    }),
  );

  const arn = response.ARN;
  if (arn == null) {
    throw new Error(`CreateSecret returned no ARN for ${fullName}`);
  }

  return { arn };
};

export const describeTeamSecret = async (
  args: DescribeTeamSecretArgsIface,
): Promise<string | null> => {
  const { client } = await getSingleton();
  const fullName = buildTeamSecretPath(args.orgId, args.teamId, args.secretName);

  logger.info({ secretName: fullName }, 'SecretsManager describeTeamSecret');

  try {
    const response = await client.send(new DescribeSecretCommand({ SecretId: fullName }));

    // If the secret is scheduled for deletion, do not adopt its ARN
    if (response.DeletedDate != null) {
      logger.warn({ secretName: fullName }, 'Secret is scheduled for deletion, cannot adopt');
      return null;
    }

    return response.ARN ?? null;
  } catch (err) {
    if (err instanceof Error && err.name === 'ResourceNotFoundException') {
      return null;
    }
    throw err;
  }
};

export const putTeamSecretValue = async (args: PutTeamSecretValueArgsIface): Promise<void> => {
  const { client } = await getSingleton();

  logger.info({ arn: args.arn }, 'SecretsManager putTeamSecretValue');
  await client.send(
    new PutSecretValueCommand({
      SecretId: args.arn,
      SecretString: args.secretValue,
    }),
  );
};

export const getTeamSecretValue = async (args: GetTeamSecretValueArgsIface): Promise<string> => {
  const { client } = await getSingleton();

  logger.info({ arn: args.arn }, 'SecretsManager getTeamSecretValue');
  const response = await client.send(
    new GetSecretValueCommand({
      SecretId: args.arn,
    }),
  );

  if (response.SecretString == null) {
    throw new Error(`Secret ${args.arn} has no string value`);
  }

  return response.SecretString;
};

export const deleteTeamSecret = async (args: DeleteTeamSecretArgsIface): Promise<void> => {
  const { client } = await getSingleton();

  logger.info({ arn: args.arn }, 'SecretsManager deleteTeamSecret');
  await client.send(
    new DeleteSecretCommand({
      SecretId: args.arn,
      ForceDeleteWithoutRecovery: true,
    }),
  );
};

export const tagTeamSecret = async (args: TagTeamSecretArgsIface): Promise<void> => {
  const { client } = await getSingleton();

  const tags: AwsTagIface[] = Object.entries(args.tags).map(([Key, Value]) => ({ Key, Value }));

  logger.info({ arn: args.arn, tags }, 'SecretsManager tagTeamSecret');
  await client.send(
    new TagResourceCommand({
      SecretId: args.arn,
      Tags: tags,
    }),
  );
};

// -- Type re-exports --

export type {
  CreateTeamSecretArgsIface,
  CreateTeamSecretResultIface,
  DeleteTeamSecretArgsIface,
  DescribeTeamSecretArgsIface,
  GetTeamSecretValueArgsIface,
  PutTeamSecretValueArgsIface,
  TagTeamSecretArgsIface,
};
