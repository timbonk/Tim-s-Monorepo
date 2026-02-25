import React from 'react';
import Link from 'next/link';

import { AppType } from '../../../../types/dashboard';
import { SidebarMenuButton, SidebarMenuItem } from '@/components/ui/sidebar';
import { cn } from '@/lib/utils';

export type NavItem = {
  type: AppType;
  icon: React.ElementType;
  label: string;
  href?: string;
  onClick?: () => void;
};

type SidebarNavItemProps = {
  item: NavItem;
  pathname: string;
  isCollapsed: boolean;
  navTextStyle: React.CSSProperties;
  iconProps: {
    width: number;
    height: number;
    stroke: string;
    fill: string;
  };
};

export const SidebarNavItem = ({
  item,
  pathname,
  isCollapsed,
  navTextStyle,
  iconProps,
}: SidebarNavItemProps) => {
  const active = !!(item.href && (pathname === item.href || pathname.startsWith(item.href + '/')));
  const Icon = item.icon;

  const buttonClassName = cn(
    'group/item flex items-center rounded-lg squircle transition-colors duration-150',
    active
      ? 'bg-black/[0.06] dark:bg-white/[0.06]'
      : 'hover:bg-black/[0.06] dark:hover:bg-white/[0.06]',
    isCollapsed ? '!w-7 !h-7 justify-center shrink-0' : 'w-full gap-2 py-1 pl-2 pr-2',
  );

  const labelColor = cn(
    'text-[13px] font-medium leading-4 transition-colors duration-150',
    active ? 'text-black' : 'text-[var(--color-gray-gray-11,#646464)]',
    !active && 'group-hover/item:text-black',
  );

  const children = (
    <>
      <span className="flex items-center justify-center text-primary">
        <Icon {...iconProps} />
      </span>
      {!isCollapsed && (
        <span className={labelColor} style={navTextStyle}>
          {item.label}
        </span>
      )}
    </>
  );

  if (item.href) {
    return (
      <SidebarMenuItem>
        <SidebarMenuButton
          asChild
          isActive={active}
          tooltip={item.label}
          className={buttonClassName}
        >
          <Link href={item.href}>{children}</Link>
        </SidebarMenuButton>
      </SidebarMenuItem>
    );
  }

  return (
    <SidebarMenuItem>
      <SidebarMenuButton
        isActive={active}
        tooltip={item.label}
        className={buttonClassName}
        onClick={item.onClick}
      >
        {children}
      </SidebarMenuButton>
    </SidebarMenuItem>
  );
};
