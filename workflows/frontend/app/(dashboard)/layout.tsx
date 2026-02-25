'use client';

import AppSidebar from '../components/dashboard/Sidebar';
import AgentDetailSidebar from './agents/detail/components/sidebar/sidebar';
import { usePathname } from 'next/navigation';
import { hideSidebarPageList } from '@/lists/navigation/hideSidebarPageList';
import { hideAtlasPageList } from '@/lists/navigation/hideAtlasPageList';
import { AGENTS_DETAIL } from '@/constants/apis.ts/internal-routes/agents';
import { AnimatePresence } from 'framer-motion';
import { ACTIONS_API_ROUTE, AGENTS_API_ROUTE } from '@/constants/apis.ts/internal-routes/routes';
import AudioEngine from '@/components/AudioEngine';
import { AtlasWebSocketProvider } from './tickets/contexts/AtlasWebSocketContext';
import { FloatingChatWidget } from '@/components/ui/chat/FloatingChatWidget';
import { TesterSidebar } from './agents/detail/components/side-windows/tester-sidebar';
import { useAtomValue } from 'jotai';
import {
  isAtlasSidebarOpenAtom,
  atlasSidebarWidthAtom,
  SidebarContentMode,
  testerSidebarWidthAtom,
} from '@/jotai/dashboard';
import { useTesterSidebar } from './agents/hooks/useTesterSidebar';
import { useEffect, useRef } from 'react';
import { SidebarInset, SidebarProvider } from '@/components/ui/sidebar';

const Layout = ({ children }: { children: React.ReactNode }) => {
  const pathname = usePathname();
  const isAtlasSidebarOpen = useAtomValue(isAtlasSidebarOpenAtom);
  const atlasSidebarWidth = useAtomValue(atlasSidebarWidthAtom);
  const testerSidebarWidth = useAtomValue(testerSidebarWidthAtom);
  const { mode: sidebarContentMode, open: isTesterSidebarOpen, show } = useTesterSidebar();

  const isAgentDetailPage = pathname?.startsWith(`/${AGENTS_API_ROUTE}/${AGENTS_DETAIL}`);
  const isActionsDetailPage = pathname?.startsWith(`/actions/action_`);
  const prevIsAgentDetailPageRef = useRef<boolean | null>(null);

  useEffect(() => {
    if (prevIsAgentDetailPageRef.current === null) {
      prevIsAgentDetailPageRef.current = isAgentDetailPage;
      return;
    }

    const wasAgentDetailPage = prevIsAgentDetailPageRef.current;
    prevIsAgentDetailPageRef.current = isAgentDetailPage;

    if (isAgentDetailPage && !wasAgentDetailPage && !isTesterSidebarOpen) {
      show(SidebarContentMode.TESTER);
    }
  }, [isAgentDetailPage, isTesterSidebarOpen, show]);

  const shouldHideSidebar =
    hideSidebarPageList.some((path) => pathname?.startsWith(path)) && !isAgentDetailPage;
  const shouldShowAtlas = !hideAtlasPageList.some((path) => pathname?.startsWith(path));
  const contentMarginRight =
    (isAtlasSidebarOpen ? atlasSidebarWidth : 0) +
    (isAgentDetailPage && isTesterSidebarOpen ? testerSidebarWidth : 0);

  const showMainSidebar = !shouldHideSidebar && !isAgentDetailPage && !isActionsDetailPage;

  return (
    <AtlasWebSocketProvider>
      <SidebarProvider className="h-screen overflow-hidden">
        <AudioEngine />
        {!shouldHideSidebar && (
          <AnimatePresence mode="wait">
            {showMainSidebar && <AppSidebar key="main-sidebar" />}
            {isActionsDetailPage && <div />}
            {isAgentDetailPage && <AgentDetailSidebar key="agent-detail-sidebar" />}
          </AnimatePresence>
        )}
        <SidebarInset className="overflow-hidden">
          <div
            className="overflow-hidden h-full min-h-0"
            style={{
              marginRight: `${contentMarginRight}px`,
              transition: 'margin-right 0.3s ease-out',
            }}
          >
            {children}
          </div>
        </SidebarInset>
        {shouldShowAtlas && <FloatingChatWidget />}
        {isAgentDetailPage && <TesterSidebar />}
      </SidebarProvider>
    </AtlasWebSocketProvider>
  );
};

export default Layout;
