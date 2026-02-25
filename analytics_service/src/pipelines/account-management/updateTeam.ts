import * as PostgresClient from 'src/clients/postgres/index.js';
import * as dalPsql from 'src/dal/psql/index.js';
import type { AuthUserIface } from 'src/http/middleware/auth.js';
import { logger } from 'src/logger.js';
import { queryGetTeamById } from './shared.js';

interface UpdateTeamArgsIface {
  gitSyncEnabled: boolean;
  user: AuthUserIface;
}

export interface UpdateTeamResponseIface {
  success: boolean;
  teamId: string;
}

export const updateTeam = async (args: UpdateTeamArgsIface): Promise<UpdateTeamResponseIface> => {
  const { user } = args;

  // Resolve team from user context (same as Django's X-Team-Id header)
  const team = await queryGetTeamById({ teamId: user.teamId, orgId: user.orgId });
  if (team == null) {
    throw new Error('Team not found');
  }

  await PostgresClient.Primary.query<dalPsql.Primary.Accounts.TeamIface>(
    `UPDATE accounts_team
     SET git_sync_enabled = $1, updated_at = NOW()
     WHERE id = $2
     RETURNING *`,
    [args.gitSyncEnabled, team.id],
  );

  logger.info({ teamId: team.id, gitSyncEnabled: args.gitSyncEnabled }, 'Updated team settings');

  return { success: true, teamId: team.id };
};
