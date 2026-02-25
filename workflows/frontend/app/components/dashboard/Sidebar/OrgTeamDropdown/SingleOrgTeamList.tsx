'use client';

import React, { useCallback } from 'react';
import Link from 'next/link';

import { DropdownMenuItem } from '@/components/ui/dropdown-menu';
import { cn } from '@/lib/utils';
import CheckIcon from '@/app/components/icons/nucleo/outline/check';
import Gear2Icon from '@/app/components/icons/nucleo/outline/gear-2';
import type { SessionTeamInfo } from '@/types/teams';
import { TeamMenuItem } from './TeamMenuItem';

type Team = SessionTeamInfo['available_teams'][number];

type SingleOrgTeamListProps = {
  teams: Team[];
  currentTeamId?: string;
  isGigaEmployee: boolean;
  navTextStyle: React.CSSProperties;
  sectionLabelStyle: React.CSSProperties;
  onSelectTeam: (teamId: string | null) => void;
};

export const SingleOrgTeamList = ({
  teams,
  currentTeamId,
  isGigaEmployee,
  navTextStyle,
  sectionLabelStyle,
  onSelectTeam,
}: SingleOrgTeamListProps) => {
  const handleSelectDefaultTeam = useCallback(() => {
    onSelectTeam(null);
  }, [onSelectTeam]);

  return (
    <div className="flex flex-col gap-1.5 py-2">
      <div className="flex items-center h-5 px-3">
        <span
          className="text-[10px] font-mono uppercase tracking-[0.08em] text-[#8d8d8d]"
          style={sectionLabelStyle}
        >
          Select Team
        </span>
      </div>
      <div className="px-1 flex flex-col gap-1.5">
        {teams.length === 0 && (
          <DropdownMenuItem
            onSelect={handleSelectDefaultTeam}
            className={cn(
              '!h-7 !py-1.5 !pl-1 !pr-2 !rounded-lg cursor-pointer',
              'focus:!bg-black/[0.06] dark:focus:!bg-white/[0.08]',
            )}
          >
            <div className="flex items-center gap-2 flex-1 min-w-0">
              <div className="size-[18px] rounded-[6px] bg-gradient-to-b from-pink-200 to-violet-600 flex items-center justify-center shrink-0 ring-[0.75px] ring-inset ring-black/15">
                <span
                  className="text-[10px] font-medium font-mono text-white uppercase"
                  style={navTextStyle}
                >
                  T
                </span>
              </div>
              <span className="text-[12px] font-medium flex-1 truncate" style={navTextStyle}>
                Default Team
              </span>
              {!currentTeamId && (
                <CheckIcon
                  width={12}
                  height={12}
                  stroke="currentColor"
                  className="text-primary ml-auto shrink-0"
                />
              )}
            </div>
          </DropdownMenuItem>
        )}
        {teams.map((team) => (
          <TeamMenuItem
            key={team.id}
            team={team}
            isActive={team.id === currentTeamId}
            navTextStyle={navTextStyle}
            onSelect={onSelectTeam}
          />
        ))}
      </div>
      {isGigaEmployee && (
        <>
          <div className="h-1 flex items-center px-0">
            <div className="w-full border-b border-black/[0.06] dark:border-white/[0.1]" />
          </div>
          <div className="px-1">
            <DropdownMenuItem
              asChild
              className="!h-7 !py-1.5 !pl-1 !pr-2 !rounded-lg cursor-pointer"
            >
              <Link href="/teams" className="flex items-center gap-2">
                <div className="size-[18px] flex items-center justify-center shrink-0">
                  <Gear2Icon
                    width={12}
                    height={12}
                    stroke="currentColor"
                    className="text-primary"
                  />
                </div>
                <span className="text-[12px] font-medium">Manage teams</span>
              </Link>
            </DropdownMenuItem>
          </div>
        </>
      )}
    </div>
  );
};
