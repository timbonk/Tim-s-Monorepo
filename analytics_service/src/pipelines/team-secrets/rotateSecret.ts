import * as AwsClient from 'src/clients/aws/index.js';
import * as PostgresClient from 'src/clients/postgres/index.js';
import * as dalPsql from 'src/dal/psql/index.js';
import type { AuthUserIface } from 'src/http/middleware/auth.js';
import { logger } from 'src/logger.js';
import {
  generateValueHint,
  queryGetSecretById,
  queryInsertAuditLog,
  serializeSecret,
} from './shared.js';
import type { SecretResponseIface } from './shared.js';

interface RotateSecretArgsIface {
  secretId: string;
  secretValue: string;
  user: AuthUserIface;
}

export const rotateSecret = async (args: RotateSecretArgsIface): Promise<SecretResponseIface> => {
  const { user } = args;

  // 1. Validate secret exists and is not disabled
  const secret = await queryGetSecretById({
    secretId: args.secretId,
    teamId: user.teamId,
    orgId: user.orgId,
  });
  if (secret == null) {
    throw new Error('Secret not found');
  }
  if (secret.status === dalPsql.Primary.Credentials.SecretStatus.Disabled) {
    throw new Error('Cannot rotate a disabled secret');
  }

  // 2. Read old value from AWS for compensation, then update
  const oldSecretValue = await AwsClient.SecretsManager.getTeamSecretValue({
    arn: secret.aws_secret_arn,
  });

  await AwsClient.SecretsManager.putTeamSecretValue({
    arn: secret.aws_secret_arn,
    secretValue: args.secretValue,
  });

  // 3. Update DB records in a transaction
  const valueHint = generateValueHint(args.secretValue);
  let updatedSecret: dalPsql.Primary.Credentials.TeamSecretIface | null = null;

  try {
    await PostgresClient.Primary.useTransaction(async (scopedCli) => {
      const updateResult = await scopedCli.query<dalPsql.Primary.Credentials.TeamSecretIface>(
        `UPDATE credentials_teamsecret
         SET value_hint = $1, updated_at = NOW()
         WHERE id = $2
         RETURNING *`,
        [valueHint, args.secretId],
      );
      if (updateResult.rows[0] == null) {
        throw new Error(`Secret ${args.secretId} not found during value hint update`);
      }
      updatedSecret = updateResult.rows[0];

      await queryInsertAuditLog(scopedCli.query, {
        secretId: args.secretId,
        eventType: dalPsql.Primary.Credentials.AuditEventType.Rotated,
        performedById: user.userId,
        performedByName: user.email,
        metadata: {},
      });
    });
  } catch (err) {
    // Compensate: revert AWS secret to old value
    try {
      await AwsClient.SecretsManager.putTeamSecretValue({
        arn: secret.aws_secret_arn,
        secretValue: oldSecretValue,
      });
      logger.info(
        { secretId: args.secretId },
        'Compensated: reverted AWS secret value after DB failure',
      );
    } catch (compensationErr) {
      logger.error(
        { secretId: args.secretId, err: compensationErr },
        'Failed to compensate: could not revert AWS secret value after DB failure',
      );
    }

    throw err;
  }

  if (updatedSecret == null) {
    throw new Error(`Secret ${args.secretId} not found after rotate`);
  }

  logger.info({ secretId: args.secretId, name: secret.name }, 'Rotated secret');
  return serializeSecret(updatedSecret);
};
