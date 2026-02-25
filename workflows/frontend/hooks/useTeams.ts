import { useAtomValue, useSetAtom } from 'jotai';
import {
  selectedTeamIdWithPersistenceAtom,
  currentTeamAtom,
  sessionTeamInfoAtom,
} from '@/jotai/teams';
import { toast } from 'sonner';

/**
 * SIMPLE TEAM MANAGEMENT HOOK
 *
 * - Get current active team (user selection OR default fallback)
 * - Get available teams for switching
 * - Switch teams (saved to localStorage)
 */
export const useTeams = () => {
  const currentTeam = useAtomValue(currentTeamAtom);
  const sessionInfo = useAtomValue(sessionTeamInfoAtom);
  const setSelectedTeamId = useSetAtom(selectedTeamIdWithPersistenceAtom);

  const setActiveTeam = (teamId: string | null) => {
    try {
      // Validate team exists if not null
      if (teamId && sessionInfo?.available_teams) {
        const teamExists = sessionInfo.available_teams.some((team) => team.id === teamId);

        if (!teamExists) {
          toast.error('Selected team is no longer available.');
          return;
        }
      }

      setSelectedTeamId(teamId);
    } catch (error) {
      toast.error('Failed to switch teams. Please try again.');
    }
  };

  return {
    // Current active team (user selected OR default)
    currentTeam,

    // All available teams for switching
    availableTeams: sessionInfo?.available_teams || [],

    // Function to switch team (persists to localStorage)
    setActiveTeam,

    // Helper functions
    isDefaultTeam: currentTeam?.is_default || false,
    hasTeams: (sessionInfo?.available_teams?.length || 0) > 0,
  };
};

/**
 * Hook to get team ID for API headers
 * Returns the selected team ID OR falls back to default team ID
 */
export const useActiveTeamHeader = (): string | undefined => {
  const currentTeam = useAtomValue(currentTeamAtom);
  const sessionInfo = useAtomValue(sessionTeamInfoAtom);

  const result = currentTeam?.id || sessionInfo?.default_team_id || undefined;

  return result;
};
