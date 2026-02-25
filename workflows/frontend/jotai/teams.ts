import { atom } from 'jotai';
import { SessionTeamInfo } from '@/types/teams';

/**
 * SIMPLE TEAM STATE MANAGEMENT
 *
 * 1. Save selected team ID to localStorage
 * 2. Use it if it exists in available teams
 * 3. Fall back to default team if not found
 */

// Session team info from backend
export const sessionTeamInfoAtom = atom<SessionTeamInfo | null>(null);

// Selected team ID with localStorage persistence
export const selectedTeamIdAtom = atom<string | null>(null);

// Get/set selected team ID with localStorage persistence
export const selectedTeamIdWithPersistenceAtom = atom(
  (get) => {
    const currentValue = get(selectedTeamIdAtom);

    // Read from localStorage on first access
    if (currentValue === null && typeof window !== 'undefined') {
      const stored = localStorage.getItem('activeTeamId');
      return stored;
    }

    return currentValue;
  },
  (get, set, newTeamId: string | null) => {
    set(selectedTeamIdAtom, newTeamId);

    // Save to localStorage
    if (typeof window !== 'undefined') {
      if (newTeamId) {
        localStorage.setItem('activeTeamId', newTeamId);
      } else {
        localStorage.removeItem('activeTeamId');
      }
    }
  },
);

// Current active team - simple logic
export const currentTeamAtom = atom((get) => {
  const sessionInfo = get(sessionTeamInfoAtom);
  const selectedTeamId = get(selectedTeamIdWithPersistenceAtom);

  if (!sessionInfo) {
    return null;
  }

  // If user selected a team, try to use it
  if (selectedTeamId) {
    const selectedTeam = sessionInfo.available_teams.find((team) => team.id === selectedTeamId);
    if (selectedTeam) {
      return selectedTeam;
    }
  }

  // Fall back to default team
  const defaultTeam = sessionInfo.available_teams.find((team) => team.is_default);
  return defaultTeam || null;
});
