import * as PostgresClient from 'src/clients/postgres/index.js';
import * as dalPsql from 'src/dal/psql/index.js';
import type { AuthUserIface } from 'src/http/middleware/auth.js';
import { queryGetTeamById, serializeMembership } from './shared.js';
import type { MembershipResponseIface } from './shared.js';

interface ListMembersArgsIface {
  teamId: string;
  user: AuthUserIface;
}

export const listMembers = async (
  args: ListMembersArgsIface,
): Promise<MembershipResponseIface[]> => {
  // Validate team exists in user's org
  const team = await queryGetTeamById({ teamId: args.teamId, orgId: args.user.orgId });
  if (team == null) {
    throw new Error('Team not found');
  }

  // Validate user is a member of this team
  const membershipCheck =
    await PostgresClient.Primary.query<dalPsql.Primary.Accounts.TeamMembershipIface>(
      `SELECT * FROM accounts_teammembership WHERE team_id = $1 AND user_id = $2`,
      [args.teamId, args.user.userId],
    );
  if (membershipCheck.rows[0] == null) {
    throw new Error('Access denied');
  }

  // Fetch all members
  const result = await PostgresClient.Primary.query<dalPsql.Primary.Accounts.TeamMembershipIface>(
    `SELECT * FROM accounts_teammembership
       WHERE team_id = $1
       ORDER BY created_at ASC`,
    [args.teamId],
  );
  return result.rows.map(serializeMembership);
};
