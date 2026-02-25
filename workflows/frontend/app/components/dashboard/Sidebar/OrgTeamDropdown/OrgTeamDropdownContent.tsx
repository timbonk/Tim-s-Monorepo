'use client';

import React, { useCallback, useEffect, useRef, useState } from 'react';
import { useAuthInfo } from '@propelauth/react';

import { DropdownMenuContent } from '@/components/ui/dropdown-menu';
import { cn } from '@/lib/utils';
import { getAccountConfigs } from '@/app/(dashboard)/dashboard/actions';
import type { SessionTeamInfo } from '@/types/teams';
import type { Org } from '@/app/auth/org';
import { OrgTeamSubmenu } from './OrgTeamSubmenu';
import { SingleOrgTeamList } from './SingleOrgTeamList';

type OrgTeamDropdownContentProps = {
  orgDetails: Org[];
  activeOrg: Org | null;
  currentTeam: { id?: string } | null;
  availableTeams: SessionTeamInfo['available_teams'];
  setActiveOrg: (org: Org | null) => void;
  setActiveTeam: (teamId: string | null) => void;
  isGigaEmployee: boolean;
  navTextStyle: React.CSSProperties;
  sectionLabelStyle: React.CSSProperties;
};

type Team = SessionTeamInfo['available_teams'][number];

const EMPTY_TEAMS: Team[] = [];

/**
 * Note (albert): All of this state should probably be fetched with a single network call.
 */

export const OrgTeamDropdownContent = ({
  orgDetails,
  activeOrg,
  currentTeam,
  availableTeams,
  setActiveOrg,
  setActiveTeam,
  isGigaEmployee,
  navTextStyle,
  sectionLabelStyle,
}: OrgTeamDropdownContentProps) => {
  const { tokens } = useAuthInfo();
  const [orgTeamsById, setOrgTeamsById] = useState<Record<string, Team[]>>({});
  const fetchedOrgIdsRef = useRef(new Set<string>());
  const [pendingTeamSelection, setPendingTeamSelection] = useState<{
    orgId: string;
    teamId: string | null;
  } | null>(null);

  useEffect(() => {
    if (!tokens || !orgDetails?.length) return;

    const orgsToFetch = orgDetails.filter(
      (org) => org.orgId !== activeOrg?.orgId && !fetchedOrgIdsRef.current.has(org.orgId),
    );

    if (orgsToFetch.length === 0) return;

    orgsToFetch.forEach((org) => fetchedOrgIdsRef.current.add(org.orgId));

    void Promise.all(
      orgsToFetch.map(async (org) => {
        try {
          const token = await tokens.getAccessTokenForOrg(org.orgId);
          const configs = await getAccountConfigs(token.accessToken);
          return { orgId: org.orgId, teams: configs?.team_info?.available_teams || [] };
        } catch (error) {
          console.error('Failed to load teams for org', org.orgId, error);
          return { orgId: org.orgId, teams: [] as Team[] };
        }
      }),
    ).then((results) => {
      setOrgTeamsById((prev) => {
        const next = { ...prev };
        results.forEach((r) => {
          next[r.orgId] = r.teams;
        });
        return next;
      });
    });
  }, [activeOrg?.orgId, orgDetails, tokens]);

  useEffect(() => {
    if (!pendingTeamSelection) return;
    if (activeOrg?.orgId !== pendingTeamSelection.orgId) return;

    if (pendingTeamSelection.teamId === null) {
      setActiveTeam(null);
      setPendingTeamSelection(null);
      return;
    }

    const isTeamReady = availableTeams.some((team) => team.id === pendingTeamSelection.teamId);
    if (!isTeamReady) return;

    setActiveTeam(pendingTeamSelection.teamId);
    setPendingTeamSelection(null);
  }, [activeOrg?.orgId, availableTeams, pendingTeamSelection, setActiveTeam]);

  const handleSelectTeamForOrg = useCallback(
    (org: Org, teamId: string | null) => {
      if (org.orgId === activeOrg?.orgId) {
        setActiveTeam(teamId);
        return;
      }
      setPendingTeamSelection({ orgId: org.orgId, teamId });
      setActiveOrg(org);
    },
    [activeOrg?.orgId, setActiveOrg, setActiveTeam],
  );

  return (
    <DropdownMenuContent
      align="start"
      sideOffset={6}
      className={cn(
        'w-[262px] !p-0 py-2 squircle !rounded-lg overflow-clip',
        'bg-[#fcfcfc] dark:bg-[#1a1a1a]',
        'shadow-[0_0_0_0.75px_rgba(0,0,0,0.1),0_12px_60px_0_rgba(0,0,0,0.1),0_16px_64px_0_rgba(0,0,0,0.1),0_16px_36px_-20px_rgba(0,0,0,0.2)]',
        'dark:shadow-[0_0_0_0.75px_rgba(255,255,255,0.08),0_12px_60px_0_rgba(0,0,0,0.45),0_16px_64px_0_rgba(0,0,0,0.45),0_16px_36px_-20px_rgba(0,0,0,0.7)]',
      )}
    >
      {orgDetails?.length > 1 ? (
        <div className="flex flex-col gap-1.5 py-2">
          <div className="flex items-center h-5 px-3">
            <span
              className="text-[10px] font-mono uppercase tracking-[0.08em] text-[#8d8d8d]"
              style={sectionLabelStyle}
            >
              Select Organization
            </span>
          </div>
          <div className="px-1 flex flex-col gap-1.5">
            {orgDetails.map((org) => {
              const isActiveOrg = org.orgId === activeOrg?.orgId;
              const orgTeams = isActiveOrg
                ? availableTeams
                : (orgTeamsById[org.orgId] ?? EMPTY_TEAMS);
              const isLoading = !isActiveOrg && !(org.orgId in orgTeamsById);

              return (
                <OrgTeamSubmenu
                  key={org.orgId}
                  org={org}
                  teams={orgTeams}
                  isLoading={isLoading}
                  isActiveOrg={isActiveOrg}
                  currentTeamId={currentTeam?.id}
                  isGigaEmployee={isGigaEmployee}
                  navTextStyle={navTextStyle}
                  sectionLabelStyle={sectionLabelStyle}
                  onSelectTeam={handleSelectTeamForOrg}
                />
              );
            })}
          </div>
        </div>
      ) : (
        <SingleOrgTeamList
          teams={availableTeams}
          currentTeamId={currentTeam?.id}
          isGigaEmployee={isGigaEmployee}
          navTextStyle={navTextStyle}
          sectionLabelStyle={sectionLabelStyle}
          onSelectTeam={setActiveTeam}
        />
      )}
    </DropdownMenuContent>
  );
};
