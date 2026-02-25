import * as PostgresClient from 'src/clients/postgres/index.js';
import * as dalPsql from 'src/dal/psql/index.js';
import type { AuthUserIface } from 'src/http/middleware/auth.js';
import { queryGetSecretById, serializeAuditLog } from './shared.js';
import type { AuditLogResponseIface } from './shared.js';

interface GetAuditLogsArgsIface {
  secretId: string;
  limit: number;
  user: AuthUserIface;
}

export const getAuditLogs = async (
  args: GetAuditLogsArgsIface,
): Promise<AuditLogResponseIface[]> => {
  // Verify the secret belongs to this team before returning logs
  const secret = await queryGetSecretById({
    secretId: args.secretId,
    teamId: args.user.teamId,
    orgId: args.user.orgId,
  });
  if (secret == null) {
    throw new Error('Secret not found');
  }

  const result =
    await PostgresClient.Primary.query<dalPsql.Primary.Credentials.SecretAuditLogIface>(
      `SELECT *
       FROM credentials_secretauditlog
       WHERE secret_id = $1
       ORDER BY created_at DESC
       LIMIT $2`,
      [args.secretId, args.limit],
    );
  return result.rows.map(serializeAuditLog);
};
