import { getDefaultStore } from 'jotai';
import { currentTeamAtom } from '@/jotai/teams';

const store = getDefaultStore();

interface GetAuthHeadersArgsIface {
  accessToken: string | null | undefined;
  contentType?: string;
  teamId?: string;
}

/**
 * Helper to construct API headers with Authentication and Team context.
 *
 * Includes:
 * - Authorization: Bearer <token>
 * - Content-Type: application/json (optional)
 * - X-Team-Id: <active_team_id> (if selected)
 */
export const getAuthHeaders = (args: GetAuthHeadersArgsIface): Record<string, string> => {
  const { accessToken, contentType, teamId } = { contentType: 'application/json', ...args };
  const headers: Record<string, string> = {
    Authorization: `Bearer ${accessToken || ''}`,
  };

  if (contentType) {
    headers['Content-Type'] = contentType;
  }

  // Use explicit teamId if provided (e.g. from Server Actions)
  if (teamId) {
    headers['X-Team-Id'] = teamId;
  } else {
    // Fallback to client-side store (only works in Client Components)
    try {
      const team = store.get(currentTeamAtom);
      if (team?.id) {
        headers['X-Team-Id'] = team.id;
      }
    } catch (e) {
      // Ignore store access errors (e.g. on server)
    }
  }

  return headers;
};
