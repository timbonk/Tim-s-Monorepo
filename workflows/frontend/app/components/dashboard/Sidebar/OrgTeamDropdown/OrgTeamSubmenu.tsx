'use client';

import React, { useCallback } from 'react';
import Link from 'next/link';

import {
  DropdownMenuItem,
  DropdownMenuSub,
  DropdownMenuSubContent,
  DropdownMenuSubTrigger,
} from '@/components/ui/dropdown-menu';
import { cn } from '@/lib/utils';
import CaretRightIcon from '@/app/components/icons/nucleo/fill/caret-right';
import CheckIcon from '@/app/components/icons/nucleo/outline/check';
import Gear2Icon from '@/app/components/icons/nucleo/outline/gear-2';
import type { SessionTeamInfo } from '@/types/teams';
import type { Org } from '@/app/auth/org';
import { TeamMenuItem } from './TeamMenuItem';

type Team = SessionTeamInfo['available_teams'][number];

type OrgTeamSubmenuProps = {
  org: Org;
  teams: Team[];
  isLoading: boolean;
  isActiveOrg: boolean;
  currentTeamId?: string;
  isGigaEmployee: boolean;
  navTextStyle: React.CSSProperties;
  sectionLabelStyle: React.CSSProperties;
  onSelectTeam: (org: Org, teamId: string | null) => void;
};

export const OrgTeamSubmenu = ({
  org,
  teams,
  isLoading,
  isActiveOrg,
  currentTeamId,
  isGigaEmployee,
  navTextStyle,
  sectionLabelStyle,
  onSelectTeam,
}: OrgTeamSubmenuProps) => {
  const handleSelectDefaultTeam = useCallback(() => {
    onSelectTeam(org, null);
  }, [onSelectTeam, org]);

  const handleSelectTeam = useCallback(
    (teamId: string) => {
      onSelectTeam(org, teamId);
    },
    [onSelectTeam, org],
  );

  return (
    <DropdownMenuSub>
      <DropdownMenuSubTrigger
        className={cn(
          'group !h-7 !py-1.5 !pl-1 !pr-2 !rounded-lg cursor-pointer !text-primary [&>svg:last-child]:hidden',
          'focus:!bg-black/[0.06] data-[state=open]:!bg-black/[0.06] dark:focus:!bg-white/[0.08] dark:data-[state=open]:!bg-white/[0.08]',
        )}
      >
        <div className="flex items-center gap-2 flex-1 min-w-0">
          <div className="size-[18px] rounded-[6px] bg-gradient-to-b from-blue-300 to-blue-600 flex items-center justify-center shrink-0 ring-[0.75px] ring-inset ring-black/20">
            <span
              className="text-[10px] font-medium font-mono text-white uppercase"
              style={navTextStyle}
            >
              {org.orgName?.[0] || '?'}
            </span>
          </div>
          <span className="text-[12px] font-medium truncate" style={navTextStyle}>
            {org.orgName}
          </span>
        </div>
        <div className="ml-auto flex items-center">
          {isActiveOrg && (
            <CheckIcon
              width={12}
              height={12}
              stroke="currentColor"
              className="text-primary shrink-0"
            />
          )}
          <CaretRightIcon
            width={8}
            height={8}
            fill="currentColor"
            className={cn(
              'shrink-0 text-[#8d8d8d] group-hover:text-primary group-focus:text-primary group-data-[state=open]:text-primary',
              isActiveOrg && 'ml-3',
            )}
          />
        </div>
      </DropdownMenuSubTrigger>
      <DropdownMenuSubContent
        sideOffset={8}
        className={cn(
          'w-[262px] !p-0 squircle !rounded-lg overflow-clip',
          'bg-[#fcfcfc] dark:bg-[#1a1a1a]',
          'shadow-[0_0_0_0.75px_rgba(0,0,0,0.1),0_12px_60px_0_rgba(0,0,0,0.1),0_16px_64px_0_rgba(0,0,0,0.1),0_16px_36px_-20px_rgba(0,0,0,0.2)]',
          'dark:shadow-[0_0_0_0.75px_rgba(255,255,255,0.08),0_12px_60px_0_rgba(0,0,0,0.45),0_16px_64px_0_rgba(0,0,0,0.45),0_16px_36px_-20px_rgba(0,0,0,0.7)]',
        )}
      >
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
            {isLoading && (
              <DropdownMenuItem
                disabled
                className="!h-7 !py-1.5 !pl-2 !pr-2 !rounded-lg opacity-70"
              >
                <span className="text-[12px]">Loading teams...</span>
              </DropdownMenuItem>
            )}
            {!isLoading && teams.length === 0 && (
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
                  {!currentTeamId && isActiveOrg && (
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
                isActive={team.id === currentTeamId && isActiveOrg}
                navTextStyle={navTextStyle}
                onSelect={handleSelectTeam}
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
      </DropdownMenuSubContent>
    </DropdownMenuSub>
  );
};
