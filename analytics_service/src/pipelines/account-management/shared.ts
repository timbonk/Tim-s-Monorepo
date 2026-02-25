import * as PostgresClient from 'src/clients/postgres/index.js';
import * as dalPsql from 'src/dal/psql/index.js';
import * as Util from 'src/util/index.js';

// Response interfaces

export interface TeamResponseIface {
  id: string;
  name: string;
  description: string | null;
  isDefault: boolean;
  gitSyncEnabled: boolean;
  memberCount: number;
  createdAt: Date;
}

export interface MembershipResponseIface {
  id: string;
  teamId: string;
  userId: string;
  userName: string | null;
  userEmail: string | null;
  createdAt: Date;
}

// Serialization

export interface TeamRowWithCountIface extends dalPsql.Primary.Accounts.TeamIface {
  member_count: string;
}

export const serializeTeam = (row: TeamRowWithCountIface): TeamResponseIface => ({
  id: row.id,
  name: row.name,
  description: row.description,
  isDefault: row.is_default,
  gitSyncEnabled: row.git_sync_enabled,
  memberCount: Util.String.parseRealNumber(row.member_count) ?? 0,
  createdAt: row.created_at,
});

export const serializeMembership = (
  row: dalPsql.Primary.Accounts.TeamMembershipIface,
): MembershipResponseIface => ({
  id: row.id,
  teamId: row.team_id,
  userId: row.user_id,
  userName: row.user_name,
  userEmail: row.user_email,
  createdAt: row.created_at,
});

// Shared query helpers

interface GetTeamByIdArgsIface {
  teamId: string;
  orgId: string;
}

export const queryGetTeamById = async (
  args: GetTeamByIdArgsIface,
): Promise<dalPsql.Primary.Accounts.TeamIface | null> => {
  const result = await PostgresClient.Primary.query<dalPsql.Primary.Accounts.TeamIface>(
    `SELECT *
     FROM accounts_team
     WHERE id = $1 AND org_id = $2`,
    [args.teamId, args.orgId],
  );
  return result.rows[0] ?? null;
};
