import * as PostgresClient from 'src/clients/postgres/index.js';
import type { AuthUserIface } from 'src/http/middleware/auth.js';
import { serializeTeam } from './shared.js';
import type { TeamResponseIface, TeamRowWithCountIface } from './shared.js';

interface ListMyTeamsArgsIface {
  user: AuthUserIface;
}

export const listTeamsForUser = async (
  args: ListMyTeamsArgsIface,
): Promise<TeamResponseIface[]> => {
  const result = await PostgresClient.Primary.query<TeamRowWithCountIface>(
    `SELECT t.*,
            COUNT(m2.id) AS member_count
     FROM accounts_team t
     INNER JOIN accounts_teammembership m ON m.team_id = t.id AND m.user_id = $1
     LEFT JOIN accounts_teammembership m2 ON m2.team_id = t.id
     WHERE t.org_id = $2
     GROUP BY t.id
     ORDER BY t.created_at ASC`,
    [args.user.userId, args.user.orgId],
  );
  return result.rows.map(serializeTeam);
};
