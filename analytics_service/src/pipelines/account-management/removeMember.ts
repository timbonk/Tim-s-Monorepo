import * as PostgresClient from 'src/clients/postgres/index.js';
import * as dalPsql from 'src/dal/psql/index.js';
import type { AuthUserIface } from 'src/http/middleware/auth.js';
import { logger } from 'src/logger.js';
import { queryGetTeamById } from './shared.js';

interface RemoveMemberArgsIface {
  teamId: string;
  userId: string;
  user: AuthUserIface;
}

export const removeMember = async (args: RemoveMemberArgsIface): Promise<void> => {
  const team = await queryGetTeamById({ teamId: args.teamId, orgId: args.user.orgId });
  if (team == null) {
    throw new Error('Team not found');
  }

  // Atomic delete that refuses to remove the last member
  const result = await PostgresClient.Primary.query<dalPsql.Primary.Accounts.TeamMembershipIface>(
    `DELETE FROM accounts_teammembership
     WHERE team_id = $1 AND user_id = $2
       AND (SELECT COUNT(*) FROM accounts_teammembership WHERE team_id = $1) > 1
     RETURNING *`,
    [args.teamId, args.userId],
  );

  if (result.rows[0] != null) {
    logger.info(
      { teamId: args.teamId, userId: args.userId, removedBy: args.user.userId },
      'Removed team member',
    );
    return;
  }

  // Delete didn't happen — figure out why
  const existing = await PostgresClient.Primary.query<dalPsql.Primary.Accounts.TeamMembershipIface>(
    `SELECT * FROM accounts_teammembership WHERE team_id = $1 AND user_id = $2`,
    [args.teamId, args.userId],
  );
  if (existing.rows[0] == null) {
    // User wasn't a member — idempotent
    return;
  }

  // They are a member but the delete was blocked — they're the last one
  if (team.is_default) {
    throw new Error('Cannot remove the last member from the default team');
  }
  throw new Error(
    'Cannot remove the last member from a team. Delete the team instead or add another member first.',
  );
};
