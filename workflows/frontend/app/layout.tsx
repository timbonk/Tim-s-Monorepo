'use client';

import './globals.css';

import { AuthProvider } from '@propelauth/react';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { useAtom, useAtomValue, useSetAtom } from 'jotai';
import { useEffect, useRef } from 'react';
import { Provider } from 'react-redux';
import { PersistGate } from 'redux-persist/integration/react';

import { useConfigs } from '@/app/(dashboard)/dashboard/page.state';
import { PHProvider } from '@/app/provider';
import { Toaster } from '@/components/ui/sonner';
import { useAppFavicon } from '@/hooks/use-app-favicon';
import { orgConfigsAtom } from '@/jotai/auth';
import { globalTicketFilterAtom } from '@/jotai/dashboard';
import { sessionTeamInfoAtom } from '@/jotai/teams';
import { TRPCProvider } from '@/lib/trpc';
import { getDashboardInitialState } from '@/lib/urlParams/ticketFilterUrlParams';
import { fontClassNames } from '@/packages/styles/fonts';
import { UIRoot } from '@/packages/ui';
import { OrgConfigs } from '@/types/auth';

import AuthWrapper from './auth/AuthWrapper';
import { OrgProvider } from './auth/org';
import { AppContextProvider } from './context/app-context';
import { persistor, store } from './state/index';

const queryClient = new QueryClient();

const OrgConfigsLoader = () => {
  const { data: fetchedOrgConfigs } = useConfigs();
  const [orgConfigs, setOrgConfigs] = useAtom(orgConfigsAtom);
  const setGlobalTicketFilter = useSetAtom(globalTicketFilterAtom);
  const setSessionTeamInfo = useSetAtom(sessionTeamInfoAtom);
  const currentSessionTeamInfo = useAtomValue(sessionTeamInfoAtom);
  const hasHydratedRef = useRef(false);

  // Hydrate session team info once from cached org configs on initial mount to avoid empty render while preventing stale teams during org switches (org.tsx handles updates afterwards).
  useEffect(() => {
    if (!hasHydratedRef.current && orgConfigs?.team_info && !currentSessionTeamInfo) {
      setSessionTeamInfo(orgConfigs.team_info);
    }
    // Always mark as hydrated after first run to prevent stale cache from being applied later
    hasHydratedRef.current = true;
  }, [orgConfigs, currentSessionTeamInfo, setSessionTeamInfo]);

  // Save org configs to storage AND set global filters
  useEffect(() => {
    if (fetchedOrgConfigs) {
      setOrgConfigs(fetchedOrgConfigs as OrgConfigs);

      // Update team info from config response
      if (fetchedOrgConfigs.team_info) {
        const incoming = fetchedOrgConfigs.team_info;
        const existingStr = currentSessionTeamInfo ? JSON.stringify(currentSessionTeamInfo) : null;
        const incomingStr = JSON.stringify(incoming);
        if (existingStr !== incomingStr) {
          setSessionTeamInfo(incoming);
        }
      }

      // Set global tickets filter to the medium from orgConfigs
      if (fetchedOrgConfigs.ticket_mediums && fetchedOrgConfigs.ticket_mediums.length > 0) {
        // Check URL params first
        const { filter: urlFilter } = getDashboardInitialState();

        // Only update if we need to (prevents infinite loop)
        const shouldUpdateMedium =
          !urlFilter.ticket_medium ||
          !fetchedOrgConfigs.ticket_mediums.includes(urlFilter.ticket_medium);

        if (shouldUpdateMedium) {
          setGlobalTicketFilter((prev) => {
            // Only update if the current medium is not in the available mediums
            if (
              fetchedOrgConfigs.ticket_mediums &&
              !fetchedOrgConfigs.ticket_mediums.includes(prev.ticket_medium)
            ) {
              return {
                ...prev,
                ticket_medium: fetchedOrgConfigs.ticket_mediums[0],
              };
            }
            return prev;
          });
        }
      }
    }
  }, [
    fetchedOrgConfigs,
    setOrgConfigs,
    setGlobalTicketFilter,
    setSessionTeamInfo,
    currentSessionTeamInfo,
  ]);

  return null;
};

const RootLayout = ({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) => {
  useAppFavicon({ enable: true, useSvgFavicon: true });

  return (
    <html lang="en" data-theme="light" className={fontClassNames}>
      <body>
        <UIRoot>
          <QueryClientProvider client={queryClient}>
            <AuthProvider authUrl={process.env.NEXT_PUBLIC_AUTH_URL || ''}>
              <OrgProvider>
                <TRPCProvider>
                  <Provider store={store}>
                    <PersistGate loading={null} persistor={persistor}>
                      <PHProvider>
                        <AppContextProvider>
                          <AuthWrapper>
                            {/* <ChatWidget /> */}
                            <OrgConfigsLoader />
                            {children}
                            <Toaster />
                          </AuthWrapper>
                        </AppContextProvider>
                      </PHProvider>
                    </PersistGate>
                  </Provider>
                </TRPCProvider>
              </OrgProvider>
            </AuthProvider>
          </QueryClientProvider>
        </UIRoot>
      </body>
    </html>
  );
};

export default RootLayout;
