import * as VaultClient from 'src/clients/vault/index.js';
import * as Util from 'src/util/index.js';
import type { ValidateMembershipArgsIface } from './types.js';
import { ValidateMembershipResponseSchema } from './types.js';

const MEMBERSHIP_TTL_MS = 60_000;
const membershipCache = Util.Cache.CachedLookup<boolean>();

const fetchMembership = async (key: string): Promise<boolean | null> => {
  const [userId, teamId, orgId] = key.split(':');
  const secrets = await VaultClient.getSecrets([
    'POLICY_BACKEND_URL',
    'ANALYTICS_API_TOKEN',
  ] as const);

  const res = await fetch(`${secrets.POLICY_BACKEND_URL}/accounts/validate_team_membership`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      Authorization: `Bearer ${secrets.ANALYTICS_API_TOKEN}`,
    },
    body: JSON.stringify({ user_id: userId, org_id: orgId, team_id: teamId }),
    signal: AbortSignal.timeout(5_000),
  });

  if (!res.ok) throw new Error(`validate_team_membership responded ${res.status}`);
  const text = await res.text();
  const json = Util.Json.parseJsonResponse(text, 'validate_team_membership');
  const data = ValidateMembershipResponseSchema.parse(json);
  return data.is_member;
};

export const validateTeamMembership = async (
  args: ValidateMembershipArgsIface,
): Promise<boolean> => {
  const key = `${args.userId}:${args.teamId}:${args.orgId}`;
  try {
    const result = await membershipCache.getOne({
      key,
      ttl: MEMBERSHIP_TTL_MS,
      fallback: fetchMembership,
    });
    return result === true;
  } catch {
    return false;
  }
};
