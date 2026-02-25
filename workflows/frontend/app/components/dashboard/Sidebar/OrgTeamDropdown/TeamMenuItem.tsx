'use client';

import React, { useCallback } from 'react';

import { DropdownMenuItem } from '@/components/ui/dropdown-menu';
import { cn } from '@/lib/utils';
import CheckIcon from '@/app/components/icons/nucleo/outline/check';
import type { SessionTeamInfo } from '@/types/teams';

type Team = SessionTeamInfo['available_teams'][number];

type TeamMenuItemProps = {
  team: Team;
  isActive: boolean;
  navTextStyle: React.CSSProperties;
  onSelect: (teamId: string) => void;
};

export const TeamMenuItem = ({ team, isActive, navTextStyle, onSelect }: TeamMenuItemProps) => {
  const handleSelect = useCallback(() => {
    onSelect(team.id);
  }, [onSelect, team.id]);

  return (
    <DropdownMenuItem
      onSelect={handleSelect}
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
            {team.name?.[0] || '?'}
          </span>
        </div>
        <span className="text-[12px] font-medium flex-1 truncate" style={navTextStyle}>
          {team.name}
        </span>
        {isActive && (
          <CheckIcon
            width={12}
            height={12}
            stroke="currentColor"
            className="text-primary ml-auto shrink-0"
          />
        )}
      </div>
    </DropdownMenuItem>
  );
};
