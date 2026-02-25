'use client';

import { TicketsTable } from './components/tickets-table/tickets-table';
import { ActiveTab } from './types';
import React, { useEffect, useRef } from 'react';
import { useAtom } from 'jotai';
import { parseTicketsURLParams } from '@/lib/urlParams/ticketFilterUrlParams';
import { ticketsTicketFilterAtom, activeTabAtom, syncWithGlobalFilterAtom } from '@/jotai/tickets';
import { serializeTicketsFilterToURLParams } from '@/lib/urlParams/ticketFilterUrlParams';
import { globalTicketFilterAtom } from '@/jotai/dashboard';
import { useSearchParams } from 'next/navigation';
import { TicketsToolbar } from './components/tickets-toolbar';

const DashboardTabs = [{ id: ActiveTab.TICKETS, label: 'Tickets' }];

const StatsV2 = () => {
  const [activeTab, setActiveTab] = useAtom(activeTabAtom);
  const [ticketFilter, setTicketFilter] = useAtom(ticketsTicketFilterAtom);
  const [globalTicketFilter, setGlobalTicketFilter] = useAtom(globalTicketFilterAtom);
  const [_globalFilter, syncWithGlobal] = useAtom(syncWithGlobalFilterAtom);

  const searchParams = useSearchParams();

  // Reset to overview if invalid tab
  useEffect(() => {
    const isValidTab = DashboardTabs.some((tab) => tab.id === activeTab);
    if (!isValidTab) {
      setActiveTab(ActiveTab.TICKETS);
    }
  }, [activeTab, setActiveTab]);

  // Add a ref to track if we're updating from URL
  const isUpdatingFromUrl = useRef(false);

  // URL sync effect
  useEffect(() => {
    // Add a check to prevent unnecessary updates
    if (isUpdatingFromUrl.current) {
      isUpdatingFromUrl.current = false;
      return;
    }

    // Prevent URL updates during initial render
    if (document.readyState !== 'complete') {
      return;
    }

    // Use a ref to track if we're already updating the URL
    const isUpdating = { current: false };

    if (!isUpdating.current) {
      isUpdating.current = true;

      // Use RAF to ensure we're not in the middle of a render cycle
      requestAnimationFrame(() => {
        const params = serializeTicketsFilterToURLParams({
          filter: ticketFilter,
          activeTab: activeTab,
          globalFilter: globalTicketFilter,
        });

        const currentParams = new URLSearchParams(window.location.search);
        const callId = currentParams.get('call_id');
        const conversationId = currentParams.get('conversation_id');

        if (callId) {
          params.set('call_id', callId);
        }
        if (conversationId) {
          params.set('conversation_id', conversationId);
        }

        const newParamsString = params.toString();
        const currentParamsString = new URLSearchParams(window.location.search).toString();

        // Only update if the URL actually changed
        if (newParamsString !== currentParamsString) {
          try {
            window.history.pushState({}, '', `${window.location.pathname}?${newParamsString}`);
          } catch (e) {
            console.error('Failed to update URL:', e);
          }
        }

        isUpdating.current = false;
      });
    }

    // No cleanup needed for requestAnimationFrame
  }, [ticketFilter, activeTab, globalTicketFilter]);

  // Listen for popstate (browser back/forward)
  useEffect(() => {
    const handlePopState = () => {
      isUpdatingFromUrl.current = true;
      const params = new URLSearchParams(window.location.search);
      const { filter, activeTab: newTab } = parseTicketsURLParams(params);

      setActiveTab(newTab);
      setTicketFilter((prev) => ({ ...prev, ...filter }));
    };

    window.addEventListener('popstate', handlePopState);
    return () => window.removeEventListener('popstate', handlePopState);
  }, []);

  // Check for tab parameter in URL (Signals tab removed; default to tickets)
  useEffect(() => {
    const tabParam = searchParams.get('tab');
    if (tabParam) {
      setActiveTab(ActiveTab.TICKETS);
    }
  }, [searchParams, setActiveTab]);

  useEffect(() => {
    syncWithGlobal();
  }, [globalTicketFilter]);

  // Signals tab removed; no special clear needed here.

  return (
    <div className="h-full min-h-0">
      {activeTab === 'tickets' ? (
        <div className="flex h-full min-h-0 flex-col overflow-hidden bg-background">
          <TicketsToolbar />
          <div className="flex-1 min-h-0 px-2 pt-2">
            <TicketsTable />
          </div>
        </div>
      ) : null}
    </div>
  );
};

export default StatsV2;
