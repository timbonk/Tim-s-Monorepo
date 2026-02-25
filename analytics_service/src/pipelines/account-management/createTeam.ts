import { uuidv7 } from 'uuidv7';
import * as PostgresClient from 'src/clients/postgres/index.js';
import * as PropelAuthClient from 'src/clients/propelauth/index.js';
import * as dalPsql from 'src/dal/psql/index.js';
import type { AuthUserIface } from 'src/http/middleware/auth.js';
import { logger } from 'src/logger.js';
import { serializeTeam } from './shared.js';
import type { TeamResponseIface, TeamRowWithCountIface } from './shared.js';

interface CreateTeamArgsIface {
  name: string;
  description: string;
  user: AuthUserIface;
}

export const createTeam = async (args: CreateTeamArgsIface): Promise<TeamResponseIface> => {
  const { user } = args;
  const teamId = uuidv7();

  const creatorMetadata = await PropelAuthClient.fetchUserMetadataByUserId({
    userId: user.userId,
    includeOrgs: false,
  });
  const creatorName =
    `${creatorMetadata?.firstName ?? ''} ${creatorMetadata?.lastName ?? ''}`.trim() || null;

  let insertedTeam: TeamRowWithCountIface | null = null;

  try {
    await PostgresClient.Primary.useTransaction(async (scopedCli) => {
      const teamResult = await scopedCli.query<dalPsql.Primary.Accounts.TeamIface>(
        `INSERT INTO accounts_team
           (id, org_id, name, description, is_default, git_sync_enabled, created_at, updated_at)
         VALUES ($1, $2, $3, $4, false, false, NOW(), NOW())
         RETURNING *`,
        [teamId, user.orgId, args.name, args.description === '' ? null : args.description],
      );
      if (teamResult.rows[0] == null) {
        throw new Error(`Failed to insert team ${teamId}`);
      }

      // TODO: Why are user_name/user_email denormalized on accounts_teammembership? We could just join against PropelAuth user data when listing members instead of caching it here.
      // Auto-add the creator as a member
      await scopedCli.query<dalPsql.Primary.Accounts.TeamMembershipIface>(
        `INSERT INTO accounts_teammembership
           (id, team_id, user_id, user_name, user_email, created_at)
         VALUES ($1, $2, $3, $4, $5, NOW())
         RETURNING *`,
        [uuidv7(), teamId, user.userId, creatorName, creatorMetadata?.email ?? null],
      );

      insertedTeam = { ...teamResult.rows[0], member_count: '1' };
    });
  } catch (err) {
    if (
      err instanceof PostgresClient.DatabaseError &&
      err.code === '23505' &&
      err.table === 'accounts_team' &&
      err.constraint != null
    ) {
      throw new Error('A team with this name already exists in the organization');
    }
    throw err;
  }

  if (insertedTeam == null) {
    throw new Error(`Failed to insert team ${teamId}`);
  }

  logger.info({ teamId, name: args.name, orgId: user.orgId }, 'Created team');
  return serializeTeam(insertedTeam);
};
