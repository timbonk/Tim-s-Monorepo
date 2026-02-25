import * as AwsClient from 'src/clients/aws/index.js';
import * as PostgresClient from 'src/clients/postgres/index.js';
import * as dalPsql from 'src/dal/psql/index.js';
import type { AuthUserIface } from 'src/http/middleware/auth.js';
import { logger } from 'src/logger.js';
import {
  queryGetSecretById,
  queryInsertAuditLog,
  queryUpdateSecretStatus,
  serializeSecret,
} from './shared.js';
import type { SecretResponseIface } from './shared.js';

interface EnableSecretArgsIface {
  secretId: string;
  user: AuthUserIface;
}

export const enableSecret = async (args: EnableSecretArgsIface): Promise<SecretResponseIface> => {
  const { user } = args;

  // 1. Validate secret exists and is not already active
  const secret = await queryGetSecretById({
    secretId: args.secretId,
    teamId: user.teamId,
    orgId: user.orgId,
  });
  if (secret == null) {
    throw new Error('Secret not found');
  }
  if (secret.status === dalPsql.Primary.Credentials.SecretStatus.Active) {
    throw new Error('Secret is already active');
  }

  // 2. Tag in AWS as active (outside transaction)
  await AwsClient.SecretsManager.tagTeamSecret({
    arn: secret.aws_secret_arn,
    tags: { status: dalPsql.Primary.Credentials.SecretStatus.Active },
  });

  // 3. Update DB records in a transaction
  let updatedSecret: dalPsql.Primary.Credentials.TeamSecretIface | null = null;

  try {
    await PostgresClient.Primary.useTransaction(async (scopedCli) => {
      updatedSecret = await queryUpdateSecretStatus(
        scopedCli.query,
        args.secretId,
        dalPsql.Primary.Credentials.SecretStatus.Active,
      );

      await queryInsertAuditLog(scopedCli.query, {
        secretId: args.secretId,
        eventType: dalPsql.Primary.Credentials.AuditEventType.Enabled,
        performedById: user.userId,
        performedByName: user.email,
        metadata: {},
      });
    });
  } catch (err) {
    // Compensate: revert AWS tag to disabled
    try {
      await AwsClient.SecretsManager.tagTeamSecret({
        arn: secret.aws_secret_arn,
        tags: { status: dalPsql.Primary.Credentials.SecretStatus.Disabled },
      });
      logger.info(
        { secretId: args.secretId },
        'Compensated: reverted AWS tag to disabled after DB failure',
      );
    } catch (compensationErr) {
      logger.error(
        { secretId: args.secretId, err: compensationErr },
        'Failed to compensate: could not revert AWS tag after DB failure',
      );
    }

    throw err;
  }

  if (updatedSecret == null) {
    throw new Error(`Secret ${args.secretId} not found after enable`);
  }

  logger.info({ secretId: args.secretId, name: secret.name }, 'Enabled secret');
  return serializeSecret(updatedSecret);
};
