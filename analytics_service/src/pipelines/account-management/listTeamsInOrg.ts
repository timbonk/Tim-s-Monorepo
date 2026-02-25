import * as PostgresClient from 'src/clients/postgres/index.js';
import type { AuthUserIface } from 'src/http/middleware/auth.js';
import { serializeTeam } from './shared.js';
import type { TeamResponseIface, TeamRowWithCountIface } from './shared.js';

interface ListTeamsArgsIface {
  user: AuthUserIface;
}

export const listTeamsInOrg = async (args: ListTeamsArgsIface): Promise<TeamResponseIface[]> => {
  const result = await PostgresClient.Primary.query<TeamRowWithCountIface>(
    `SELECT t.*,
            COUNT(m.id) AS member_count
     FROM accounts_team t
     LEFT JOIN accounts_teammembership m ON m.team_id = t.id
     WHERE t.org_id = $1
     GROUP BY t.id
     ORDER BY t.created_at ASC`,
    [args.user.orgId],
  );
  return result.rows.map(serializeTeam);
};
