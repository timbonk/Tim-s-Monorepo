'use client';

import React, { useCallback, useState } from 'react';
import { Mail, ChevronsUpDown } from 'lucide-react';
import MicrophoneIcon from '@/app/components/icons/nucleo/outline/microphone';
import ChatBubbleIcon from '@/app/components/icons/nucleo/outline/chat-bubble';
import { useAtom, useAtomValue } from 'jotai';
import { cn } from '@/lib/utils';
import { Popover, PopoverContent, PopoverTrigger } from '@/components/ui/popover';
import { ticketsTicketFilterAtom } from '@/jotai/tickets';
import { globalTicketFilterAtom } from '@/jotai/dashboard';
import { orgConfigsAtom } from '@/jotai/auth';
import { TicketMedium } from '../../../types';
import { DEFAULT_TICKETS_TABLE_FILTER } from '@/app/(dashboard)/dashboard/constants';
import { TOOLBAR_ELEVATION_SHADOW, DROPDOWN_ELEVATION_SHADOW } from '../constants';
import { InterfaceOptionRow, type InterfaceOption } from './InterfaceOptionRow';

const MEDIUM_CONFIG: Record<string, { label: string; icon: InterfaceOption['icon'] }> = {
  [TicketMedium.VOICE]: { label: 'Voice', icon: MicrophoneIcon },
  [TicketMedium.CHAT]: { label: 'Chat', icon: ChatBubbleIcon },
  [TicketMedium.EMAIL]: { label: 'Email', icon: Mail },
};

export interface InterfacesDropdownProps {
  className?: string;
}

export const InterfacesDropdown: React.FC<InterfacesDropdownProps> = ({ className }) => {
  const [open, setOpen] = useState(false);
  const [globalTicketFilter, setGlobalTicketFilter] = useAtom(globalTicketFilterAtom);
  const [, setTicketFilter] = useAtom(ticketsTicketFilterAtom);
  const orgConfigs = useAtomValue(orgConfigsAtom);

  const availableTicketMediums = orgConfigs?.ticket_mediums || [];
  const currentMedium = globalTicketFilter.ticket_medium;

  const options: InterfaceOption[] = availableTicketMediums
    .filter((m) => MEDIUM_CONFIG[m])
    .map((m) => ({
      value: m,
      label: MEDIUM_CONFIG[m].label,
      icon: MEDIUM_CONFIG[m].icon,
    }));

  const selectedValue = currentMedium;

  const defaultOption: InterfaceOption = {
    value: TicketMedium.VOICE,
    label: 'Voice',
    icon: MicrophoneIcon,
  };
  const triggerOption = options.find((o) => o.value === selectedValue) || defaultOption;

  const handleSelect = useCallback(
    (value: string) => {
      const medium = value as TicketMedium;

      if (globalTicketFilter.ticket_medium !== medium) {
        setGlobalTicketFilter((prev) => ({
          ...prev,
          ticket_medium: medium,
        }));
      }

      setTicketFilter({
        ...DEFAULT_TICKETS_TABLE_FILTER,
        time_range: globalTicketFilter.time_range,
        ticket_medium: medium,
      });

      setOpen(false);
    },
    [globalTicketFilter, setGlobalTicketFilter, setTicketFilter],
  );

  return (
    <Popover open={open} onOpenChange={setOpen}>
      <PopoverTrigger asChild>
        <button
          type="button"
          className={cn(
            'flex items-center gap-1.5 h-7 bg-[#fcfcfc] pl-1.5 pr-2 py-1.5 rounded-lg shrink-0 overflow-hidden transition-colors hover:bg-[#f5f5f5]',
            className,
          )}
          style={{ boxShadow: TOOLBAR_ELEVATION_SHADOW }}
        >
          <div className="flex items-center justify-center size-5 rounded-md">
            <triggerOption.icon className="size-3 text-[#202020]" width={12} height={12} />
          </div>
          <span className="text-[13px] font-medium leading-4 whitespace-nowrap text-[#202020]">
            {triggerOption.label}
          </span>
          <ChevronsUpDown className="size-3 text-[#bbbbbb] shrink-0" />
        </button>
      </PopoverTrigger>
      <PopoverContent
        align="start"
        sideOffset={6}
        className="w-[240px] px-0 py-2 flex flex-col gap-2 border-0 bg-[#fcfcfc] rounded-lg"
        style={{ boxShadow: DROPDOWN_ELEVATION_SHADOW }}
      >
        <div className="flex items-center h-5 px-3 py-1.5">
          <span className="text-[10px] font-normal leading-3 text-[#8d8d8d] uppercase font-mono tracking-wide">
            Select interface
          </span>
        </div>

        <div className="flex flex-col gap-2 px-1">
          {options.map((option) => (
            <InterfaceOptionRow
              key={option.value}
              option={option}
              isSelected={option.value === selectedValue}
              onSelect={handleSelect}
            />
          ))}
        </div>
      </PopoverContent>
    </Popover>
  );
};
