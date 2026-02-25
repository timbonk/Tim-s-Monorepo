import { uuidv7 } from 'uuidv7';
import * as PostgresClient from 'src/clients/postgres/index.js';
import * as PropelAuthClient from 'src/clients/propelauth/index.js';
import * as dalPsql from 'src/dal/psql/index.js';
import type { AuthUserIface } from 'src/http/middleware/auth.js';
import { logger } from 'src/logger.js';
import { queryGetTeamById, serializeMembership } from './shared.js';
import type { MembershipResponseIface } from './shared.js';

interface AddMemberArgsIface {
  teamId: string;
  userId: string;
  user: AuthUserIface;
}

export const addMember = async (args: AddMemberArgsIface): Promise<MembershipResponseIface> => {
  const team = await queryGetTeamById({ teamId: args.teamId, orgId: args.user.orgId });
  if (team == null) {
    throw new Error('Team not found');
  }

  // Verify target user belongs to this org
  const targetUser = await PropelAuthClient.fetchUserMetadataByUserId({
    userId: args.userId,
    includeOrgs: true,
  });
  if (targetUser?.orgIdToOrgInfo?.[args.user.orgId] == null) {
    throw new Error('User is not a member of this organization');
  }

  let membership: dalPsql.Primary.Accounts.TeamMembershipIface;

  try {
    const targetName = `${targetUser.firstName ?? ''} ${targetUser.lastName ?? ''}`.trim() || null;
    const result = await PostgresClient.Primary.query<dalPsql.Primary.Accounts.TeamMembershipIface>(
      `INSERT INTO accounts_teammembership (id, team_id, user_id, user_name, user_email, created_at)
       VALUES ($1, $2, $3, $4, $5, NOW())
       RETURNING *`,
      [uuidv7(), args.teamId, args.userId, targetName, targetUser.email],
    );
    if (result.rows[0] == null) {
      throw new Error('Failed to add member');
    }
    membership = result.rows[0];
  } catch (err) {
    if (err instanceof PostgresClient.DatabaseError && err.code === '23505') {
      throw new Error('User is already a member of this team');
    }
    throw err;
  }

  logger.info(
    { teamId: args.teamId, userId: args.userId, addedBy: args.user.userId },
    'Added team member',
  );
  return serializeMembership(membership);
};
