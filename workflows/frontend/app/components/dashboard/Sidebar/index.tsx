'use client';

import React, { useEffect, useMemo } from 'react';
import { usePathname } from 'next/navigation';
import { useAtomValue, useSetAtom } from 'jotai';

import { AppType } from '../../../../types/dashboard';
import Toast from '../../base/toast';
import { NotificationBell } from '@/app/components/dashboard/Sidebar/NotificationBell';
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuTrigger,
} from '@/components/ui/dropdown-menu';
import {
  Sidebar,
  SidebarContent,
  SidebarFooter,
  SidebarGroup,
  SidebarGroupLabel,
  SidebarHeader,
  SidebarMenu,
  useSidebar,
} from '@/components/ui/sidebar';
import { Tooltip, TooltipContent, TooltipTrigger } from '@/components/ui/tooltip';
import { cn } from '@/lib/utils';
import { EXTERNAL_API_ROUTE } from '@/constants/apis.ts/internal-routes/routes';
import { useLogoutFunction, useRedirectFunctions, useAuthInfo } from '@propelauth/react';

import { useOrg } from '@/app/auth/org';
import useIsUserInGiga from '@/hooks/auth/useIsGigaEmployee';
import { activeOrgAtom, orgConfigsAtom } from '@/jotai/auth';
import useIsLeastRole from '@/hooks/auth/useIsLeastRole';
import { AuthRole } from '@/types/auth';
import { PlayerControlsProvider } from '@/components/media/audio/PlayerControls';
import { audioPlayerInitializedAtom } from '@/lib/audioAtoms';
import { SidebarAudioPlayer } from '../SidebarAudioPlayer';
import { useTeams } from '@/hooks/useTeams';
import { LogOut, User2 } from 'lucide-react';

import House6Icon from '@/app/components/icons/nucleo/outline/house-6';
import StickerSquareIcon from '@/app/components/icons/nucleo/outline/sticker-square';
import Sparkle4Icon from '@/app/components/icons/nucleo/outline/sparkle-4';
import CreditCardIcon from '@/app/components/icons/nucleo/outline/credit-card';
import Sparkle2Icon from '@/app/components/icons/nucleo/outline/sparkle-2';
import NotebookIcon from '@/app/components/icons/nucleo/outline/notebook';
import CubeIcon from '@/app/components/icons/nucleo/outline/cube';
import PhoneIcon from '@/app/components/icons/nucleo/outline/phone';
import FocusIcon from '@/app/components/icons/nucleo/outline/focus';
import ButtonIcon from '@/app/components/icons/nucleo/outline/button';
import CodeIcon from '@/app/components/icons/nucleo/outline/code';
import CursorRippleIcon from '@/app/components/icons/nucleo/outline/cursor-ripple';
import BookOpen2Icon from '@/app/components/icons/nucleo/outline/book-open-2';
import MessageIcon from '@/app/components/icons/nucleo/outline/message';
import ChevronDownIcon from '@/app/components/icons/nucleo/outline/chevron-down';
import DotsIcon from '@/app/components/icons/nucleo/outline/dots';
import AirplayIcon from '@/app/components/icons/nucleo/outline/airplay';
import DatabaseIcon from '@/app/components/icons/nucleo/outline/database';
import Page2Icon from '@/app/components/icons/nucleo/outline/page-2';
import SidebarLeftIcon from '@/app/components/icons/nucleo/outline/sidebar-left';
import { SidebarNavItem, type NavItem } from '@/app/components/dashboard/Sidebar/SidebarNavItem';
import { useBottomGradientVisibility } from '@/app/components/dashboard/Sidebar/useBottomGradientVisibility';
import { isSidebarShrunkAtom } from '@/jotai/navigation';
import { OrgTeamDropdownContent } from '@/app/components/dashboard/Sidebar/OrgTeamDropdown/OrgTeamDropdownContent';

const ICON_PROPS = {
  width: 12,
  height: 12,
  stroke: 'currentColor',
  fill: 'none',
} as const;

const navTextStyle = {
  fontFeatureSettings: "'ss11' on, 'cv09' on, 'liga' off, 'calt' off",
  textBoxTrim: 'both',
  textBoxEdge: 'cap alphabetic',
} as unknown as React.CSSProperties;

const sectionLabelStyle = {
  fontFeatureSettings: "'calt' off, 'liga' off",
  textBoxTrim: 'both',
  textBoxEdge: 'cap alphabetic',
} as unknown as React.CSSProperties;

const DOCS_LINK = 'https://docs.giga.ai/';
const SUPPORT_LINK = 'mailto:support@giga.ai';

const PAGE_TITLES_BY_PATH: Array<{ path: string; title: string }> = [
  { path: '/dashboard', title: 'Dashboard | Giga' },
  { path: '/tickets', title: 'Tickets | Giga' },
  { path: '/insights', title: 'Insights | Giga' },
  { path: '/billing', title: 'Billing | Giga' },
  { path: '/stats', title: 'Dashboard | Giga' },
  { path: '/mobile_numbers', title: 'Mobile Numbers | Giga' },
  { path: '/actions', title: 'APIs | Giga' },
  { path: '/agents', title: 'Agents | Giga' },
  { path: '/knowledge', title: 'Knowledge | Giga' },
  { path: '/intents', title: 'Intents | Giga' },
  { path: '/code_blocks', title: 'Code Blocks | Giga' },
  { path: '/qa-view', title: 'Automated QA | Giga' },
  { path: '/qa', title: 'Manual QA | Giga' },
  { path: '/teams', title: 'Teams | Giga' },
  { path: '/custom_fields', title: 'Custom Fields | Giga' },
  { path: '/shared_policies', title: 'Shared Policies | Giga' },
  { path: '/secrets', title: 'Secrets | Giga' },
];

const getPageTitleFromPath = (pathname: string): string => {
  const matchedPage = PAGE_TITLES_BY_PATH.find((page) => pathname.includes(page.path));
  if (matchedPage) {
    return matchedPage.title;
  }
  if (pathname !== '/') {
    const itemType = pathname.split('/').filter(Boolean)[0];
    if (itemType) {
      return `${itemType.charAt(0).toUpperCase() + itemType.slice(1)} | Giga`;
    }
  }
  return 'Giga';
};

const AppSidebar = () => {
  const pathname = usePathname();
  const { navScrollRef, showBottomGradient } = useBottomGradientVisibility();
  const { state, setOpen, isMobile } = useSidebar();
  const isCollapsed = state === 'collapsed';
  const setIsSidebarShrunk = useSetAtom(isSidebarShrunkAtom);

  const isAudioPlayerInitialized = useAtomValue(audioPlayerInitializedAtom);
  const { getSortedOrgs, setActiveOrg } = useOrg();
  const activeOrg = useAtomValue(activeOrgAtom);
  const orgConfigs = useAtomValue(orgConfigsAtom);

  const { redirectToAccountPage } = useRedirectFunctions();
  const logOutFunction = useLogoutFunction();
  const { userClass } = useAuthInfo();

  const orgDetails = getSortedOrgs();
  const isInternalOwner = useIsLeastRole(AuthRole.INTERNAL_OWNER);
  const isAdmin = useIsLeastRole(AuthRole.ADMIN);
  const isGigaEmployee = useIsUserInGiga();

  const { currentTeam, availableTeams, setActiveTeam } = useTeams();

  const hasVoiceTicketMedium = orgConfigs?.ticket_mediums?.includes('voice');

  const firstName = userClass?.firstName ?? '';
  const lastName = userClass?.lastName ?? '';
  const fullName = `${firstName} ${lastName}`.trim();
  const userInitial = (firstName?.[0] || lastName?.[0] || 'U').toUpperCase();
  const pictureUrl = userClass?.pictureUrl;

  useEffect(() => {
    document.title = getPageTitleFromPath(pathname);
  }, [pathname]);

  useEffect(() => {
    setIsSidebarShrunk(isCollapsed);
  }, [isCollapsed, setIsSidebarShrunk]);

  useEffect(() => {
    if (isMobile && !isCollapsed) {
      setOpen(false);
    }
  }, [isMobile, isCollapsed, setOpen]);

  const handleSignOut = async (): Promise<void> => {
    try {
      await logOutFunction(true);
    } catch (err) {
      Toast.notify({
        type: 'error',
        message: 'Failed to sign out',
        className: 'bottom-4 left-4 text-sm py-2 px-3',
        duration: 3000,
      });
    }
  };

  const analyticsItems: NavItem[] = useMemo(
    () => [
      { type: 'Dashboard', icon: House6Icon, label: 'Home', href: '/dashboard' },
      { type: 'Tickets', icon: StickerSquareIcon, label: 'Tickets', href: '/tickets' },
      { type: 'Insights' as AppType, icon: Sparkle4Icon, label: 'Insights', href: '/insights' },
      ...(isAdmin
        ? [{ type: 'Billing' as AppType, icon: CreditCardIcon, label: 'Billing', href: '/billing' }]
        : []),
    ],
    [isAdmin],
  );

  const agentsItems: NavItem[] = useMemo(
    () => [
      { type: 'Agent' as AppType, icon: Sparkle2Icon, label: 'Agents', href: '/agents' },
      {
        type: 'Policies' as AppType,
        icon: Page2Icon,
        label: 'Shared policies',
        href: '/shared_policies',
      },
      { type: 'KnowledgeBase', icon: BookOpen2Icon, label: 'Knowledge base', href: '/knowledge' },
      { type: 'APIs', icon: CubeIcon, label: 'APIs', href: '/actions' },
      ...(hasVoiceTicketMedium
        ? [
            {
              type: 'Voice' as AppType,
              icon: PhoneIcon,
              label: 'Mobile numbers',
              href: '/mobile_numbers',
            },
          ]
        : []),
      { type: 'Intents', icon: AirplayIcon, label: 'Intents', href: '/intents' },
      { type: 'CustomFields', icon: ButtonIcon, label: 'Custom fields', href: '/custom_fields' },
      { type: 'CodeBlocks' as AppType, icon: CodeIcon, label: 'Code blocks', href: '/code_blocks' },
      { type: 'Secrets' as AppType, icon: DatabaseIcon, label: 'Secrets', href: '/secrets' },
    ],
    [hasVoiceTicketMedium],
  );

  const reviewItems: NavItem[] = useMemo(
    () => [
      { type: 'QAView', icon: FocusIcon, label: 'QA review', href: '/qa-view' },
      { type: 'ManualQA' as AppType, icon: CursorRippleIcon, label: 'Manual QA', href: '/qa' },
    ],
    [],
  );

  const helpItems: NavItem[] = useMemo(
    () => [
      {
        type: 'Documentation',
        icon: NotebookIcon,
        label: 'Documentation',
        onClick: () => window.open(DOCS_LINK, '_blank'),
      },
      {
        type: 'Support' as AppType,
        icon: MessageIcon,
        label: 'Support',
        onClick: () => window.open(SUPPORT_LINK, '_blank'),
      },
    ],
    [],
  );

  const teamInitial = (currentTeam?.name?.[0] || 'T').toUpperCase();

  const orgTeamDropdownContent = (
    <OrgTeamDropdownContent
      orgDetails={orgDetails}
      activeOrg={activeOrg}
      currentTeam={currentTeam}
      availableTeams={availableTeams}
      setActiveOrg={setActiveOrg}
      setActiveTeam={setActiveTeam}
      isGigaEmployee={isGigaEmployee}
      navTextStyle={navTextStyle}
      sectionLabelStyle={sectionLabelStyle}
    />
  );

  return (
    <Sidebar collapsible="icon" mobileMode="inline" variant="inset" className="squircle">
      <div className={cn('flex flex-col h-full py-3.5', isCollapsed ? 'gap-0' : 'gap-4')}>
        {/* Header */}
        <SidebarHeader className="!py-0 px-3 !gap-0">
          <div
            className={cn(
              'flex items-center',
              isCollapsed ? 'flex-col items-center gap-5' : 'flex-row gap-2',
            )}
          >
            {isCollapsed ? (
              <>
                {/* Expand toggle */}
                {!isMobile && (
                  <Tooltip>
                    <TooltipTrigger asChild>
                      <button
                        onClick={() => setOpen(true)}
                        className="mt-[2px] p-1.5 rounded-lg squircle hover:bg-black/[0.06] dark:hover:bg-white/[0.06] transition-colors shrink-0"
                        aria-label="Expand sidebar"
                      >
                        <SidebarLeftIcon {...ICON_PROPS} />
                      </button>
                    </TooltipTrigger>
                    <TooltipContent side="right">Expand sidebar</TooltipContent>
                  </Tooltip>
                )}

                {/* Org chip */}
                <DropdownMenu>
                  <DropdownMenuTrigger asChild>
                    <button
                      className={cn(
                        'flex items-center justify-center p-2 rounded-lg squircle overflow-clip shrink-0',
                        'bg-[#fcfcfc] dark:bg-[#1a1a1a]',
                        'shadow-[0_0_0_0.75px_rgba(0,0,0,0.1),0_2px_3px_-2px_rgba(0,0,0,0.1),0_3px_12px_-4px_rgba(0,0,0,0.1),0_4px_16px_-8px_rgba(0,0,0,0.1)]',
                        'dark:shadow-[0_0_0_0.75px_rgba(255,255,255,0.08),0_2px_3px_-2px_rgba(0,0,0,0.4),0_3px_12px_-4px_rgba(0,0,0,0.4),0_4px_16px_-8px_rgba(0,0,0,0.4)]',
                        'outline-none focus-visible:ring-2 focus-visible:ring-ring',
                      )}
                      aria-label="Switch team"
                    >
                      {currentTeam != null ? (
                        <div className="size-[18px] rounded-[6px] bg-gradient-to-b from-pink-200 to-violet-600 flex items-center justify-center shrink-0 ring-[0.75px] ring-inset ring-black/20">
                          <span
                            className="text-[11px] font-medium font-mono text-white uppercase leading-3"
                            style={navTextStyle}
                          >
                            {teamInitial}
                          </span>
                        </div>
                      ) : (
                        <div className="size-[18px]" />
                      )}
                    </button>
                  </DropdownMenuTrigger>
                  {orgTeamDropdownContent}
                </DropdownMenu>

                {/* Bell */}
                <Tooltip>
                  <TooltipTrigger asChild>
                    <div>
                      <NotificationBell
                        dropdownSide="right"
                        dropdownAlign="start"
                        dropdownSideOffset={6}
                      />
                    </div>
                  </TooltipTrigger>
                  <TooltipContent side="right">Notifications</TooltipContent>
                </Tooltip>

                {/* Divider */}
                <div className="flex items-center justify-center w-7">
                  <div className="w-full border-b border-border/60" />
                </div>
              </>
            ) : (
              <>
                {/* Team/org dropdown */}
                <DropdownMenu>
                  <DropdownMenuTrigger asChild>
                    <button
                      className={cn(
                        'flex-1 flex items-center gap-2 h-7 py-1.5 pl-1.5 pr-2 rounded-lg squircle overflow-clip',
                        'bg-background-secondary',
                        'shadow-[0_0_0_0.75px_rgba(0,0,0,0.1),0_2px_3px_-2px_rgba(0,0,0,0.1),0_3px_12px_-4px_rgba(0,0,0,0.1),0_4px_16px_-8px_rgba(0,0,0,0.1)]',
                        'dark:shadow-[0_0_0_0.75px_rgba(255,255,255,0.08),0_2px_3px_-2px_rgba(0,0,0,0.4),0_3px_12px_-4px_rgba(0,0,0,0.4),0_4px_16px_-8px_rgba(0,0,0,0.4)]',
                        'transition-shadow duration-150',
                        'outline-none focus-visible:ring-2 focus-visible:ring-ring',
                      )}
                    >
                      {currentTeam != null ? (
                        <>
                          <div className="size-[18px] rounded-[5px] bg-gradient-to-b from-pink-200 to-violet-600 flex items-center justify-center shrink-0 ring-[0.75px] ring-inset ring-black/15">
                            <span
                              className="text-[11px] font-medium font-mono text-white uppercase leading-3"
                              style={navTextStyle}
                            >
                              {teamInitial}
                            </span>
                          </div>
                          <span
                            className="flex-1 text-[13px] font-medium text-primary truncate text-left"
                            style={navTextStyle}
                          >
                            {currentTeam?.name || 'Default Team'}
                          </span>
                        </>
                      ) : (
                        <div className="flex-1" />
                      )}
                      <ChevronDownIcon
                        width={12}
                        height={12}
                        stroke="currentColor"
                        className="text-[#b4b4b4] dark:text-[#5a5a5a] shrink-0"
                      />
                    </button>
                  </DropdownMenuTrigger>
                  {orgTeamDropdownContent}
                </DropdownMenu>

                {/* Notification bell */}
                <div className="flex items-center">
                  <NotificationBell />
                </div>

                {/* Collapse toggle */}
                {!isMobile && (
                  <button
                    onClick={() => setOpen(false)}
                    className="p-1.5 rounded-lg squircle hover:bg-black/[0.06] dark:hover:bg-white/[0.06] transition-colors shrink-0"
                    aria-label="Collapse sidebar"
                  >
                    <SidebarLeftIcon {...ICON_PROPS} />
                  </button>
                )}
              </>
            )}
          </div>
        </SidebarHeader>

        {/* Scrollable navigation */}
        <SidebarContent className="relative flex-1 min-h-0 !gap-0 !overflow-visible">
          <div
            ref={navScrollRef}
            className={cn(
              'h-full overflow-x-hidden',
              isCollapsed ? 'overflow-y-auto' : 'overflow-y-auto px-3',
            )}
            style={isCollapsed ? { overflowY: 'overlay' as never } : undefined}
          >
            <div
              className={cn(
                'flex flex-col gap-4 pb-6',
                isCollapsed && 'w-[52px] items-center pt-4',
              )}
            >
              {/* ANALYTICS */}
              <SidebarGroup className={cn('!p-0', isCollapsed && 'items-center')}>
                {!isCollapsed && (
                  <SidebarGroupLabel className="px-2 py-1.5 !h-auto">
                    <span
                      className="text-[10px] leading-3 font-mono font-normal uppercase text-[#8d8d8d]"
                      style={sectionLabelStyle}
                    >
                      Analytics
                    </span>
                  </SidebarGroupLabel>
                )}
                <SidebarMenu className={cn('!gap-[6px]', isCollapsed && 'items-center')}>
                  {analyticsItems.map((item) => (
                    <SidebarNavItem
                      key={item.type}
                      item={item}
                      pathname={pathname}
                      isCollapsed={isCollapsed}
                      navTextStyle={navTextStyle}
                      iconProps={ICON_PROPS}
                    />
                  ))}
                </SidebarMenu>
              </SidebarGroup>

              {/* AGENTS */}
              <div
                className={cn(
                  'flex items-center justify-center h-1',
                  isCollapsed ? 'w-7' : 'w-full',
                )}
              >
                <div className="w-full border-b border-border/60" />
              </div>
              <SidebarGroup className={cn('!p-0', isCollapsed && 'items-center')}>
                {!isCollapsed && (
                  <SidebarGroupLabel className="px-2 py-1.5 !h-auto">
                    <span
                      className="text-[10px] leading-3 font-mono font-normal uppercase text-[#8d8d8d]"
                      style={sectionLabelStyle}
                    >
                      Agents
                    </span>
                  </SidebarGroupLabel>
                )}
                <SidebarMenu className={cn('!gap-[6px]', isCollapsed && 'items-center')}>
                  {agentsItems.map((item) => (
                    <SidebarNavItem
                      key={item.type}
                      item={item}
                      pathname={pathname}
                      isCollapsed={isCollapsed}
                      navTextStyle={navTextStyle}
                      iconProps={ICON_PROPS}
                    />
                  ))}
                </SidebarMenu>
              </SidebarGroup>

              {/* REVIEW */}
              <div
                className={cn(
                  'flex items-center justify-center h-1',
                  isCollapsed ? 'w-7' : 'w-full',
                )}
              >
                <div className="w-full border-b border-border/60" />
              </div>
              <SidebarGroup className={cn('!p-0', isCollapsed && 'items-center')}>
                {!isCollapsed && (
                  <SidebarGroupLabel className="px-2 py-1.5 !h-auto">
                    <span
                      className="text-[10px] leading-3 font-mono font-normal uppercase text-[#8d8d8d]"
                      style={sectionLabelStyle}
                    >
                      Review
                    </span>
                  </SidebarGroupLabel>
                )}
                <SidebarMenu className={cn('!gap-[6px]', isCollapsed && 'items-center')}>
                  {reviewItems.map((item) => (
                    <SidebarNavItem
                      key={item.type}
                      item={item}
                      pathname={pathname}
                      isCollapsed={isCollapsed}
                      navTextStyle={navTextStyle}
                      iconProps={ICON_PROPS}
                    />
                  ))}
                </SidebarMenu>
              </SidebarGroup>

              {/* INTERNAL */}
              {isInternalOwner && (
                <>
                  <div
                    className={cn(
                      'flex items-center justify-center h-1',
                      isCollapsed ? 'w-7' : 'w-full',
                    )}
                  >
                    <div className="w-full border-b border-border/60" />
                  </div>
                  <SidebarGroup className={cn('!p-0', isCollapsed && 'items-center')}>
                    {!isCollapsed && (
                      <SidebarGroupLabel className="px-2 py-1.5 !h-auto">
                        <span
                          className="text-[10px] leading-3 font-mono font-normal uppercase text-[#8d8d8d]"
                          style={sectionLabelStyle}
                        >
                          Internal
                        </span>
                      </SidebarGroupLabel>
                    )}
                    <SidebarMenu className={cn('!gap-[7px]', isCollapsed && 'items-center')}>
                      <SidebarNavItem
                        item={{
                          type: 'Integrations' as AppType,
                          icon: AirplayIcon,
                          label: 'Integrations',
                          href: `/${EXTERNAL_API_ROUTE}`,
                        }}
                        pathname={pathname}
                        isCollapsed={isCollapsed}
                        navTextStyle={navTextStyle}
                        iconProps={ICON_PROPS}
                      />
                    </SidebarMenu>
                  </SidebarGroup>
                </>
              )}
            </div>
          </div>
          <div
            className={cn(
              'pointer-events-none absolute bottom-0 left-0 right-0 h-8 bg-gradient-to-t from-background-secondary to-transparent transition-opacity duration-200',
              showBottomGradient ? 'opacity-100' : 'opacity-0',
            )}
          />
        </SidebarContent>

        {/* Bottom pinned section */}
        <SidebarFooter className={cn('!py-0 px-3 !gap-4', isCollapsed && 'items-center')}>
          {/* HELP */}
          <SidebarGroup className={cn('!p-0', isCollapsed && 'items-center')}>
            {!isCollapsed && (
              <SidebarGroupLabel className="px-2 py-1.5 !h-auto">
                <span
                  className="text-[10px] leading-3 font-mono font-normal uppercase text-[#8d8d8d] dark:text-[#707070]"
                  style={sectionLabelStyle}
                >
                  Help
                </span>
              </SidebarGroupLabel>
            )}
            <SidebarMenu className={cn('!gap-[7px]', isCollapsed && 'items-center')}>
              {helpItems.map((item) => (
                <SidebarNavItem
                  key={item.type}
                  item={item}
                  pathname={pathname}
                  isCollapsed={isCollapsed}
                  navTextStyle={navTextStyle}
                  iconProps={ICON_PROPS}
                />
              ))}
            </SidebarMenu>
          </SidebarGroup>

          {/* Audio player */}
          {isAudioPlayerInitialized && !isCollapsed && (
            <div>
              <PlayerControlsProvider>
                <SidebarAudioPlayer />
              </PlayerControlsProvider>
            </div>
          )}

          <div
            className={cn('flex items-center justify-center h-1', isCollapsed ? 'w-7' : 'w-full')}
          >
            <div className="w-full border-b border-border/60" />
          </div>

          {/* User profile */}
          <div className={cn('flex items-center gap-2', isCollapsed && 'flex-col')}>
            {isCollapsed ? (
              <>
                {/* Dots menu */}
                <DropdownMenu>
                  <DropdownMenuTrigger asChild>
                    <button className="p-1.5 rounded-lg squircle hover:bg-black/[0.04] dark:hover:bg-white/[0.04] transition-colors shrink-0">
                      <DotsIcon
                        width={12}
                        height={12}
                        stroke="currentColor"
                        fill="currentColor"
                        className="text-secondary"
                      />
                    </button>
                  </DropdownMenuTrigger>
                  <DropdownMenuContent
                    align="start"
                    side="right"
                    sideOffset={8}
                    className="squircle"
                  >
                    <DropdownMenuItem
                      onClick={() => redirectToAccountPage()}
                      className="cursor-pointer"
                    >
                      <User2 className="mr-2 h-3.5 w-3.5 text-secondary" />
                      <span className="text-[13px]">Accounts</span>
                    </DropdownMenuItem>
                    <DropdownMenuItem onClick={handleSignOut} className="cursor-pointer">
                      <LogOut className="mr-2 h-3.5 w-3.5 text-secondary" />
                      <span className="text-[13px]">Sign out</span>
                    </DropdownMenuItem>
                  </DropdownMenuContent>
                </DropdownMenu>
                {/* User avatar */}
                <Tooltip>
                  <TooltipTrigger asChild>
                    <div className="size-5 rounded-full bg-primary flex items-center justify-center shrink-0 ring-[0.75px] ring-inset ring-black/15 overflow-hidden">
                      {pictureUrl ? (
                        <img src={pictureUrl} alt="User" className="size-full object-cover" />
                      ) : (
                        <span
                          className="text-[11px] font-medium font-mono text-background uppercase leading-3"
                          style={navTextStyle}
                        >
                          {userInitial}
                        </span>
                      )}
                    </div>
                  </TooltipTrigger>
                  <TooltipContent side="right">{fullName || 'User'}</TooltipContent>
                </Tooltip>
              </>
            ) : (
              <>
                <div className="flex-1 flex items-center gap-2 px-2 py-1.5 rounded-lg min-w-0">
                  <div className="size-5 rounded-full bg-primary flex items-center justify-center shrink-0 ring-[0.75px] ring-inset ring-black/15 overflow-hidden">
                    {pictureUrl ? (
                      <img src={pictureUrl} alt="User" className="size-full object-cover" />
                    ) : (
                      <span
                        className="text-[11px] font-medium font-mono text-background uppercase leading-3"
                        style={navTextStyle}
                      >
                        {userInitial}
                      </span>
                    )}
                  </div>
                  <span
                    className="text-[13px] font-medium text-primary truncate"
                    style={navTextStyle}
                  >
                    {fullName || 'User'}
                  </span>
                </div>
                <DropdownMenu>
                  <DropdownMenuTrigger asChild>
                    <button className="p-1.5 rounded-lg squircle hover:bg-black/[0.04] dark:hover:bg-white/[0.04] transition-colors shrink-0">
                      <DotsIcon
                        width={12}
                        height={12}
                        stroke="currentColor"
                        fill="currentColor"
                        className="text-secondary"
                      />
                    </button>
                  </DropdownMenuTrigger>
                  <DropdownMenuContent align="end" side="top" sideOffset={8} className="squircle">
                    <DropdownMenuItem
                      onClick={() => redirectToAccountPage()}
                      className="cursor-pointer"
                    >
                      <User2 className="mr-2 h-3.5 w-3.5 text-secondary" />
                      <span className="text-[13px]">Accounts</span>
                    </DropdownMenuItem>
                    <DropdownMenuItem onClick={handleSignOut} className="cursor-pointer">
                      <LogOut className="mr-2 h-3.5 w-3.5 text-secondary" />
                      <span className="text-[13px]">Sign out</span>
                    </DropdownMenuItem>
                  </DropdownMenuContent>
                </DropdownMenu>
              </>
            )}
          </div>
        </SidebarFooter>
      </div>
    </Sidebar>
  );
};

export default AppSidebar;
