import React, { useCallback } from 'react';
import { useOrgHelper, withRequiredAuthInfo } from '@propelauth/react';
import { createContext, useContext, useEffect, useState } from 'react';
import { activeOrgAtom, activeOrgTokenAtom, activeOrgIndexAtom } from '@/jotai/auth';
import { useAtom, useSetAtom } from 'jotai/react';
import { useQueryClient } from '@tanstack/react-query';
import { selectedTeamIdWithPersistenceAtom, sessionTeamInfoAtom } from '@/jotai/teams';
import { getAccountConfigs } from '@/app/(dashboard)/dashboard/actions';

export interface Org {
  orgId: string;
  orgName: string;
}

type OrgContextType = {
  activeOrg: Org | null;
  setActiveOrg: (org: Org | null) => void;
  orgAccessToken: string | null;
  isLoading: boolean;
  getSortedOrgs: () => Org[];
};

const OrgContext = createContext<OrgContextType | undefined>(undefined);

const OrgContextProvider = ({ children }: { children: React.ReactNode }) => {
  const [activeOrg, setActiveOrg] = useAtom(activeOrgAtom);
  const [orgAccessToken] = useAtom(activeOrgTokenAtom);
  const [isLoading, setIsLoading] = useState(false);
  const { orgHelper } = useOrgHelper();

  const getSortedOrgs = useCallback(() => {
    const orgs = orgHelper?.getOrgs() || [];
    return [...orgs].sort((a, b) => a.orgName.localeCompare(b.orgName));
  }, [orgHelper]);

  return (
    <OrgContext.Provider
      value={{
        activeOrg,
        setActiveOrg,
        orgAccessToken,
        isLoading,
        getSortedOrgs,
      }}
    >
      <Fetcher />
      {children}
    </OrgContext.Provider>
  );
};

const Fetcher = withRequiredAuthInfo(({ tokens, user }) => {
  const [activeOrg, setActiveOrg] = useAtom(activeOrgAtom);
  const setOrgAccessToken = useSetAtom(activeOrgTokenAtom);
  const setActiveOrgIndex = useSetAtom(activeOrgIndexAtom);
  const setSelectedTeamId = useSetAtom(selectedTeamIdWithPersistenceAtom);
  const setSessionTeamInfo = useSetAtom(sessionTeamInfoAtom);
  const queryClient = useQueryClient();
  const { getSortedOrgs } = useOrg();

  // Set the active org (memory), access token (memory), activeOrgId (session), index (local storage)
  const updateOrg = async (org: Org, index: number, clearTeamSelection = false) => {
    // 1) If switching orgs, clear team selection (but keep old team info visible until new data arrives)
    if (clearTeamSelection) {
      setSelectedTeamId(null);
      // Don't clear sessionTeamInfo to null - keep old team visible to prevent flash
      // It will be updated when new team info arrives below
    }

    // 2) Get token for the target org
    const token = await tokens.getAccessTokenForOrg(org.orgId);

    // 3) Commit org state
    setActiveOrg(org);
    setActiveOrgIndex(index);

    // 4) Fetch new org's team_info and set it
    try {
      const configs = await getAccountConfigs(token.accessToken);
      if (configs?.team_info) {
        setSessionTeamInfo(configs.team_info);
      } else {
        setSessionTeamInfo(null);
      }
    } catch (e) {
      console.error('Failed to fetch team info during org switch', e);
      setSessionTeamInfo(null);
    }

    // 5) Now expose the new token so queries refetch with correct team
    setOrgAccessToken(token.accessToken);

    // 6) Explicitly update session storage
    sessionStorage.setItem('active-org-id-state', org.orgId);

    // 7) Invalidate all react-queries for instant refresh
    queryClient.invalidateQueries();
  };

  useEffect(() => {
    (async () => {
      // If the activeOrgId is known get a new access token and make sure everything is correct
      if (activeOrg?.orgId) {
        const sortedOrgs = getSortedOrgs();
        const index = sortedOrgs.findIndex((org) => org.orgId === activeOrg.orgId);
        if (index !== -1) {
          // Check if this is a manual org switch by comparing with stored org
          const storedOrgId = sessionStorage.getItem('active-org-id-state');
          const isManualSwitch = Boolean(storedOrgId && storedOrgId !== activeOrg.orgId);

          // Clear team selection only on manual org switch, not on page refresh
          await updateOrg(activeOrg, index, isManualSwitch);
        }
        // If activeOrgId is not known, try to get the desired org by index, if nothing stores get the first available org
      } else {
        const sortedOrgs = getSortedOrgs();
        const storedIndex = localStorage.getItem('active-org-index-state');
        const index = storedIndex ? parseInt(storedIndex) : 0;
        const org = sortedOrgs[index] || sortedOrgs[0];

        if (org) {
          // Don't clear team selection on page refresh
          await updateOrg(org, index, false);
        }
      }
    })();
  }, [user, activeOrg?.orgId]);

  return null;
});

export { OrgContextProvider as OrgProvider };

export const useOrg = () => {
  const context = useContext(OrgContext);
  if (context === undefined) {
    throw new Error('useOrg must be used within an OrgProvider');
  }
  return context;
};

export const OrgWrapper = ({ children }: { children: React.ReactNode }) => {
  const [activeOrg] = useAtom(activeOrgAtom);

  return <div key={activeOrg?.orgId || 'no-org'}>{children}</div>;
};
