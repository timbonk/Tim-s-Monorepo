import * as PostgresClient from 'src/clients/postgres/index.js';
import * as dalPsql from 'src/dal/psql/index.js';
import type { AuthUserIface } from 'src/http/middleware/auth.js';
import { serializeMembership } from './shared.js';
import type { MembershipResponseIface } from './shared.js';

interface ListMembershipsArgsIface {
  user: AuthUserIface;
}

export const listMemberships = async (
  args: ListMembershipsArgsIface,
): Promise<MembershipResponseIface[]> => {
  const result = await PostgresClient.Primary.query<dalPsql.Primary.Accounts.TeamMembershipIface>(
    `SELECT m.*
     FROM accounts_teammembership m
     INNER JOIN accounts_team t ON t.id = m.team_id
     WHERE t.org_id = $1 AND m.user_id = $2
     ORDER BY m.created_at ASC`,
    [args.user.orgId, args.user.userId],
  );
  return result.rows.map(serializeMembership);
};
