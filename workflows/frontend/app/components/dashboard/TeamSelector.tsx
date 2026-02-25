'use client';

import React from 'react';
import { Button } from '@/components/ui/button';
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuLabel,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from '@/components/ui/dropdown-menu';
import { Users, Settings } from 'lucide-react';
import { cn } from '@/lib/utils';
import { useTeams } from '@/hooks/useTeams';
import { useIsUserInGiga } from '@/hooks/auth/useIsGigaEmployee';
import Link from 'next/link';
import { LuChevronsUpDown } from 'react-icons/lu';
import { Skeleton } from '@/components/ui/skeleton';

interface TeamSelectorProps {
  className?: string;
}

const TeamSelector = ({ className }: TeamSelectorProps) => {
  const { currentTeam, availableTeams, setActiveTeam } = useTeams();
  const isGiga = useIsUserInGiga();

  const handleTeamSwitch = (teamId: string) => {
    setActiveTeam(teamId);
  };

  const hasMultipleTeams = availableTeams.length > 1;

  if (!currentTeam) {
    // Themed loading skeleton to avoid jarring "No team" flash
    return (
      <div className={cn('flex', className)}>
        <div className="w-full">
          <Skeleton className="h-8 w-full rounded-md" />
        </div>
      </div>
    );
  }

  // If only one team and not Giga user, don't show anything
  if (!hasMultipleTeams && !isGiga) {
    return null;
  }

  // If only one team and Giga user, show only Manage Teams option
  if (!hasMultipleTeams && isGiga) {
    return (
      <div className={cn('flex', className)}>
        <DropdownMenu>
          <DropdownMenuTrigger asChild>
            <Button variant="outline" className="w-full justify-between px-3">
              <div className="flex items-center gap-1">
                <div className="bg-emerald-500/80 rounded-md p-1">
                  <Users className="h-4 w-4 text-white" />
                </div>
                <div className="flex justify-between items-center gap-1 w-[126px]">
                  <span className="text-[12.5px] font-regular">{currentTeam.name}</span>
                </div>
              </div>
              <LuChevronsUpDown className="h-4 w-4" />
            </Button>
          </DropdownMenuTrigger>
          <DropdownMenuContent align="start" className="w-[--radix-dropdown-menu-trigger-width]">
            <DropdownMenuLabel className="text-[12.5px]">Teams</DropdownMenuLabel>

            {/* Current Team - Highlighted */}
            <DropdownMenuItem className="bg-accent/50 font-medium px-2" disabled>
              <div className="flex items-center gap-2">
                <div className="bg-emerald-500/80 rounded-md p-1">
                  <Users className="h-4 w-4 text-white" />
                </div>
                <div className="flex items-center gap-1">
                  <span className="text-[12.5px] font-regular">{currentTeam.name}</span>
                </div>
              </div>
            </DropdownMenuItem>

            {/* Manage Teams option for Giga users */}
            <DropdownMenuItem asChild className="px-2">
              <Link href="/teams" className="cursor-pointer">
                <Settings className="mr-2 h-4 w-4 text-muted-foreground" />
                <span className="text-[12.5px]">Manage Teams</span>
              </Link>
            </DropdownMenuItem>
          </DropdownMenuContent>
        </DropdownMenu>
      </div>
    );
  }

  // Multiple teams - show full functionality
  return (
    <div className={cn('flex', className)}>
      <DropdownMenu>
        <DropdownMenuTrigger asChild>
          <Button variant="outline" className="w-full justify-between px-3">
            <div className="flex items-center gap-1">
              <div className="bg-emerald-500/80 rounded-md p-1">
                <Users className="h-4 w-4 text-white" />
              </div>
              <div className="flex justify-between items-center gap-1 w-[126px]">
                <span className="text-[12.5px] font-regular">{currentTeam.name}</span>
              </div>
            </div>
            <LuChevronsUpDown className="h-4 w-4" />
          </Button>
        </DropdownMenuTrigger>
        <DropdownMenuContent align="start" className="w-[--radix-dropdown-menu-trigger-width]">
          <DropdownMenuLabel className="text-[12.5px]">Teams</DropdownMenuLabel>

          {/* Current Team - Highlighted */}
          <DropdownMenuItem className="bg-accent/50 font-medium px-2" disabled>
            <div className="flex items-center gap-2">
              <div className="bg-emerald-500/80 rounded-md p-1">
                <Users className="h-4 w-4 text-white" />
              </div>
              <div className="flex items-center gap-1">
                <span className="text-[12.5px] font-regular">{currentTeam.name}</span>
              </div>
            </div>
          </DropdownMenuItem>

          {/* Other Teams */}
          {availableTeams
            .filter((team) => team.id !== currentTeam.id)
            .map((team) => (
              <DropdownMenuItem
                key={team.id}
                onClick={() => handleTeamSwitch(team.id)}
                className="cursor-pointer px-2"
              >
                <div className="flex items-center gap-2">
                  <div className="bg-emerald-500/60 rounded-md p-1">
                    <Users className="h-4 w-4 text-white" />
                  </div>
                  <div className="flex items-center gap-1">
                    <span className="text-[12.5px] font-regular">{team.name}</span>
                  </div>
                </div>
              </DropdownMenuItem>
            ))}

          {/* Manage Teams option for Giga users */}
          {isGiga && (
            <>
              <DropdownMenuSeparator />
              <DropdownMenuItem asChild className="px-2">
                <Link href="/teams" className="cursor-pointer">
                  <Settings className="mr-2 h-4 w-4 text-muted-foreground" />
                  <span className="text-[12.5px]">Manage Teams</span>
                </Link>
              </DropdownMenuItem>
            </>
          )}
        </DropdownMenuContent>
      </DropdownMenu>
    </div>
  );
};

export default TeamSelector;
