'use client';

import React, { useState } from 'react';
import BellIcon from '@/app/components/icons/nucleo/outline/bell';
import { NotificationList } from '@/components/notifications/NotificationList';
import { useUnreadCount } from '@/hooks/useNotifications';
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuTrigger,
} from '@/components/ui/dropdown-menu';
import { cn } from '@/lib/utils';

interface NotificationBellProps {
  dropdownAlign?: 'start' | 'center' | 'end';
  dropdownSide?: 'top' | 'right' | 'bottom' | 'left';
  dropdownSideOffset?: number;
}

export const NotificationBell = ({
  dropdownAlign = 'end',
  dropdownSide,
  dropdownSideOffset = 8,
}: NotificationBellProps) => {
  const [open, setOpen] = useState(false);
  const { data } = useUnreadCount();
  const unreadCount = data?.unread_count || 0;

  return (
    <DropdownMenu open={open} onOpenChange={setOpen}>
      <DropdownMenuTrigger asChild>
        <button
          className="relative flex items-center gap-2 p-1.5 rounded-lg squircle"
          aria-label="Notifications"
        >
          <BellIcon width={12} height={12} stroke="currentColor" fill="currentColor" />
          {unreadCount > 0 && (
            <span
              className={cn(
                'absolute -top-0.5 -right-0.5 flex items-center justify-center',
                'size-[6px] rounded-full',
                'bg-orange-500',
              )}
            />
          )}
        </button>
      </DropdownMenuTrigger>
      <DropdownMenuContent
        align={dropdownAlign}
        side={dropdownSide}
        className="w-[420px] p-0 bg-background-secondary border border-border shadow-md text-popover-foreground squircle"
        sideOffset={dropdownSideOffset}
      >
        <NotificationList />
      </DropdownMenuContent>
    </DropdownMenu>
  );
};
