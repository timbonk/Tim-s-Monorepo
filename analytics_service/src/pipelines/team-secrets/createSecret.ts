import * as AwsClient from 'src/clients/aws/index.js';
import * as PostgresClient from 'src/clients/postgres/index.js';
import * as dalPsql from 'src/dal/psql/index.js';
import type { AuthUserIface } from 'src/http/middleware/auth.js';
import { logger } from 'src/logger.js';
import {
  generateSecretId,
  generateValueHint,
  queryInsertAuditLog,
  serializeSecret,
} from './shared.js';
import type { SecretResponseIface } from './shared.js';

interface CreateSecretArgsIface {
  name: string;
  description: string;
  secretValue: string;
  user: AuthUserIface;
}

export const createSecret = async (args: CreateSecretArgsIface): Promise<SecretResponseIface> => {
  const { user } = args;

  // 1. Create in AWS (outside transaction to avoid holding DB connection)
  const { arn } = await AwsClient.SecretsManager.createTeamSecret({
    orgId: user.orgId,
    teamId: user.teamId,
    secretName: args.name,
    secretValue: args.secretValue,
  });

  // 2. Create DB records in a transaction
  const secretId = generateSecretId();
  const valueHint = generateValueHint(args.secretValue);

  let insertedSecret: dalPsql.Primary.Credentials.TeamSecretIface | null = null;

  try {
    await PostgresClient.Primary.useTransaction(async (scopedCli) => {
      const insertResult = await scopedCli.query<dalPsql.Primary.Credentials.TeamSecretIface>(
        `INSERT INTO credentials_teamsecret
           (id, team_id, org_id, name, description, aws_secret_arn, status, value_hint,
            created_by_id, created_by_name, created_at, updated_at)
         VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, NOW(), NOW())
         RETURNING *`,
        [
          secretId,
          user.teamId,
          user.orgId,
          args.name,
          args.description,
          arn,
          dalPsql.Primary.Credentials.SecretStatus.Active,
          valueHint,
          user.userId,
          user.email,
        ],
      );
      if (insertResult.rows[0] == null) {
        throw new Error(`Failed to insert secret ${secretId}`);
      }
      insertedSecret = insertResult.rows[0];

      await queryInsertAuditLog(scopedCli.query, {
        secretId,
        eventType: dalPsql.Primary.Credentials.AuditEventType.Created,
        performedById: user.userId,
        performedByName: user.email,
        metadata: {},
      });
    });
  } catch (err) {
    // Compensate: delete the AWS secret since the DB record was not created
    try {
      await AwsClient.SecretsManager.deleteTeamSecret({ arn });
      logger.info(
        { arn, secretName: args.name },
        'Compensated: deleted AWS secret after DB failure',
      );
    } catch (compensationErr) {
      logger.error(
        { arn, secretName: args.name, err: compensationErr },
        'Failed to compensate: could not delete AWS secret after DB failure',
      );
    }

    if (
      err instanceof PostgresClient.DatabaseError &&
      err.code === '23505' &&
      err.constraint?.includes('team_id') &&
      err.constraint?.includes('name')
    ) {
      throw new Error('A secret with this name already exists');
    }

    throw err;
  }

  if (insertedSecret == null) {
    throw new Error(`Failed to insert secret ${secretId}`);
  }

  logger.info({ secretId, name: args.name, teamId: user.teamId }, 'Created secret');
  return serializeSecret(insertedSecret);
};
