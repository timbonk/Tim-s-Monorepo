import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { useAtomValue } from 'jotai';
import { activeOrgTokenAtom } from '@/jotai/auth';
import {
  getMyTeams,
  getTeamMembers,
  getTeams,
  getTeamMemberships,
  getTeamRepoInfo,
} from '@/app/(dashboard)/teams/actions';
import { toast } from 'sonner';
import { useMemo } from 'react';

// Query keys following existing pattern
const QUERY_KEYS = {
  MY_TEAMS: 'teams.my',
  TEAM_MEMBERS: 'teams.members',
  ALL_TEAMS: 'teams.all',
  TEAM_MEMBERSHIPS: 'teams.memberships',
  TEAM_REPO_INFO: 'teams.repo_info',
} as const;

export const useMyTeams = () => {
  const accessToken = useAtomValue(activeOrgTokenAtom);

  // Debounce the access token to prevent frequent re-renders
  const debouncedToken = useMemo(() => accessToken, [accessToken]);

  return useQuery({
    queryKey: [QUERY_KEYS.MY_TEAMS, debouncedToken],
    queryFn: async () => {
      if (!debouncedToken) throw new Error('No access token available');
      return getMyTeams(debouncedToken);
    },
  });
};

export const useTeamMembers = (teamId: string) => {
  const accessToken = useAtomValue(activeOrgTokenAtom);

  // Debounce the access token to prevent frequent re-renders
  const debouncedToken = useMemo(() => accessToken, [accessToken]);

  return useQuery({
    queryKey: [QUERY_KEYS.TEAM_MEMBERS, debouncedToken, teamId],
    queryFn: async () => {
      if (!debouncedToken) throw new Error('No access token available');
      return getTeamMembers(debouncedToken, teamId);
    },
    enabled: !!teamId, // Only check teamId since we handle token in queryFn
  });
};

export const useTeamRepoInfo = (teamId: string, enabled: boolean = true) => {
  const accessToken = useAtomValue(activeOrgTokenAtom);
  const debouncedToken = useMemo(() => accessToken, [accessToken]);

  return useQuery({
    queryKey: [QUERY_KEYS.TEAM_REPO_INFO, debouncedToken, teamId],
    queryFn: async () => {
      if (!debouncedToken) throw new Error('No access token available');
      return getTeamRepoInfo(debouncedToken, teamId);
    },
    enabled: !!teamId && enabled,
  });
};

export const useAllTeams = () => {
  const accessToken = useAtomValue(activeOrgTokenAtom);

  // Debounce the access token to prevent frequent re-renders
  const debouncedToken = useMemo(() => accessToken, [accessToken]);

  return useQuery({
    queryKey: [QUERY_KEYS.ALL_TEAMS, debouncedToken],
    queryFn: async () => {
      if (!debouncedToken) throw new Error('No access token available');
      return getTeams(debouncedToken);
    },
  });
};

export const useTeamMemberships = () => {
  const accessToken = useAtomValue(activeOrgTokenAtom);

  // Debounce the access token to prevent frequent re-renders
  const debouncedToken = useMemo(() => accessToken, [accessToken]);

  return useQuery({
    queryKey: [QUERY_KEYS.TEAM_MEMBERSHIPS, debouncedToken],
    queryFn: async () => {
      if (!debouncedToken) throw new Error('No access token available');
      return getTeamMemberships(debouncedToken);
    },
  });
};

// Hook to invalidate team caches when data changes externally (e.g., admin changes)
export const useInvalidateTeamCaches = () => {
  const queryClient = useQueryClient();

  return () => {
    // Invalidate all team-related queries
    queryClient.invalidateQueries({
      queryKey: [QUERY_KEYS.MY_TEAMS],
      exact: false,
    });

    queryClient.invalidateQueries({
      queryKey: [QUERY_KEYS.TEAM_MEMBERS],
      exact: false,
    });
    queryClient.invalidateQueries({
      queryKey: [QUERY_KEYS.ALL_TEAMS],
      exact: false,
    });
    queryClient.invalidateQueries({
      queryKey: [QUERY_KEYS.TEAM_MEMBERSHIPS],
      exact: false,
    });

    // IMPORTANT: Also invalidate the account configs cache
    // This refreshes the team context used by the sidebar TeamSelector
    queryClient.invalidateQueries({
      queryKey: ['account.configs'],
      exact: false,
    });

    toast.success('Team data refreshed');
  };
};

export const useCreateTeam = () => {
  const queryClient = useQueryClient();
  const accessToken = useAtomValue(activeOrgTokenAtom);
  return useMutation({
    mutationFn: async (input: { name: string; description?: string }) => {
      if (!accessToken) throw new Error('No access token available');
      const { createTeam } = await import('./actions');
      return createTeam(accessToken, input.name, input.description);
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['account.configs'] });
      queryClient.invalidateQueries({ queryKey: ['teams.my'] });
      queryClient.invalidateQueries({ queryKey: ['teams.all'] });
    },
    onError: (err: any) => {
      const message = err?.message || 'Failed to create team';
      toast.error(message);
    },
  });
};

export const useDeleteTeam = () => {
  const queryClient = useQueryClient();
  const accessToken = useAtomValue(activeOrgTokenAtom);
  return useMutation({
    mutationFn: async (teamId: string) => {
      if (!accessToken) throw new Error('No access token available');
      const { deleteTeam } = await import('./actions');
      return deleteTeam(accessToken, teamId);
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['account.configs'] });
      queryClient.invalidateQueries({ queryKey: ['teams.my'] });
      queryClient.invalidateQueries({ queryKey: ['teams.all'] });
      queryClient.invalidateQueries({ queryKey: ['teams.members'] });
    },
    onError: (err: any) => {
      const message = err?.message || 'Failed to delete team';
      toast.error(message);
    },
  });
};

export const useAddTeamMember = () => {
  const queryClient = useQueryClient();
  const accessToken = useAtomValue(activeOrgTokenAtom);
  return useMutation({
    mutationFn: async (input: { teamId: string; userId: string }) => {
      if (!accessToken) throw new Error('No access token available');
      const { addTeamMember } = await import('./actions');
      return addTeamMember(accessToken, input.teamId, input.userId);
    },
    onSuccess: (_data, variables) => {
      queryClient.invalidateQueries({ queryKey: ['teams.members', accessToken, variables.teamId] });
      queryClient.invalidateQueries({ queryKey: ['account.configs'] });
    },
    onError: (err: any) => {
      const message = err?.message || 'Failed to add member';
      toast.error(message);
    },
  });
};

export const useRemoveTeamMember = () => {
  const queryClient = useQueryClient();
  const accessToken = useAtomValue(activeOrgTokenAtom);
  return useMutation({
    mutationFn: async (input: { teamId: string; userId: string }) => {
      if (!accessToken) throw new Error('No access token available');
      const { removeTeamMember } = await import('./actions');
      return removeTeamMember(accessToken, input.teamId, input.userId);
    },
    onSuccess: (_data, variables) => {
      queryClient.invalidateQueries({ queryKey: ['teams.members', accessToken, variables.teamId] });
      queryClient.invalidateQueries({ queryKey: ['account.configs'] });
    },
    onError: (err: any) => {
      const message = err?.message || 'Failed to remove member';
      toast.error(message);
    },
  });
};
