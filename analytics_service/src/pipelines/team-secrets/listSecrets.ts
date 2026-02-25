import * as PostgresClient from 'src/clients/postgres/index.js';
import * as dalPsql from 'src/dal/psql/index.js';
import type { AuthUserIface } from 'src/http/middleware/auth.js';
import { serializeSecret } from './shared.js';
import type { SecretResponseIface } from './shared.js';

interface ListSecretsArgsIface {
  includeDisabled: boolean;
  user: AuthUserIface;
}

export const listSecrets = async (args: ListSecretsArgsIface): Promise<SecretResponseIface[]> => {
  if (args.includeDisabled) {
    const result = await PostgresClient.Primary.query<dalPsql.Primary.Credentials.TeamSecretIface>(
      `SELECT *
       FROM credentials_teamsecret
       WHERE team_id = $1 AND org_id = $2
       ORDER BY created_at DESC`,
      [args.user.teamId, args.user.orgId],
    );
    return result.rows.map(serializeSecret);
  }

  const result = await PostgresClient.Primary.query<dalPsql.Primary.Credentials.TeamSecretIface>(
    `SELECT *
     FROM credentials_teamsecret
     WHERE team_id = $1 AND org_id = $2 AND status = $3
     ORDER BY created_at DESC`,
    [args.user.teamId, args.user.orgId, dalPsql.Primary.Credentials.SecretStatus.Active],
  );
  return result.rows.map(serializeSecret);
};
