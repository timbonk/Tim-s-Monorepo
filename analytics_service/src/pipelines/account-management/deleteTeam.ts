import * as PostgresClient from 'src/clients/postgres/index.js';
import type { AuthUserIface } from 'src/http/middleware/auth.js';
import { logger } from 'src/logger.js';
import { queryGetTeamById } from './shared.js';

interface DeleteTeamArgsIface {
  teamId: string;
  user: AuthUserIface;
}

export const deleteTeam = async (args: DeleteTeamArgsIface): Promise<void> => {
  const { user } = args;

  const team = await queryGetTeamById({ teamId: args.teamId, orgId: user.orgId });
  if (team == null) {
    throw new Error('Team not found');
  }

  if (team.is_default) {
    throw new Error('Cannot delete default team. Default teams are protected from deletion.');
  }

  // TODO: Replace hard delete with soft delete (e.g. archived_at timestamp). Hard deleting orphans team-associated resources like agents (billing consequences), secrets, and workspaces.
  const result = await PostgresClient.Primary.query(
    `DELETE FROM accounts_team WHERE id = $1 AND org_id = $2`,
    [args.teamId, user.orgId],
  );

  if (result.rowCount === 0) {
    throw new Error('Failed to delete team');
  }

  logger.info({ teamId: args.teamId, orgId: user.orgId }, 'Deleted team');
};
