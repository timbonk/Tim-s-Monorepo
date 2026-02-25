'use client';

import { useDashboardViewsWithData } from './page.state';
import { useActiveTeamHeader } from '@/hooks/useTeams';
import { TicketMedium } from './types';
import FilterDropdown from '@/components/ui/FilterDropdown';
import { DatePickerDemo, DateRangeValue } from '@/components/ui/date-range-picker';
import React, { useCallback, useEffect, useState, useMemo } from 'react';
import { Button } from '@/components/ui/button';
import CustomDashboardItemDialogue, {
  useCreateDashboardModalState,
} from '@/app/(dashboard)/custom_fields/components/dialogs/CreateDashboardItemDialog';
import { useAtom, useAtomValue } from 'jotai';
import {
  globalTicketFilterAtom,
  globalUrlSyncAtom,
  selectedViewIdSyncAtom,
  intentsDrilldownPathAtom,
  salesModeAtom,
} from '@/jotai/dashboard';
import { dateRangeLookbackList } from '@/lists/pickers/dateRangeLookbackList';
import PageContainer from '@/components/containers/PageContainer';
import PageHeader from '@/components/typography/PageHeader';
import DashboardViewPicker from './components/DashboardViewPicker';
import { generateWelcomeMessage } from '@/lib/strings/generateWelcomeMessage';
import { useDashboard } from './hooks/useDashboard';
import {
  DATE_RANGE_VALUE_TO_FILTER,
  DEFAULT_TICKETS_TABLE_FILTER,
  INTENTS_DRILLDOWN_VIEW_NAME,
  isFilteredLabel,
  stripFilteredFromArray,
} from './constants';
import { getViewScopedAgent } from './utils';
import { useAuthInfo } from '@propelauth/react';
import { ticketsTicketFilterAtom } from '@/jotai/tickets';
import { orgConfigsAtom } from '@/jotai/auth';
import { ChartSkeleton } from '@/components/charts/components/ChartSkeleton';
import { Chart, ChartsFormat, DashboardChart } from '@/app/utils/charts';
import {
  Responsive,
  WidthProvider,
  Layout,
  ResponsiveProps,
  WidthProviderProps,
} from 'react-grid-layout';
import 'react-grid-layout/css/styles.css';
import 'react-resizable/css/styles.css';
import { useSaveLayout } from './page.state';
import { GripIcon, PencilIcon } from 'lucide-react';
import {
  CustomResizeHandle,
  ROW_SIZE,
  getChartHeight,
  SMALL_DASHBOARD_TYPES,
  MEDIUM_DASHBOARD_TYPES,
  VISUAL_CHART_TYPES,
} from './components/charts/chartUtils';
import { Tooltip, TooltipContent, TooltipProvider, TooltipTrigger } from '@/components/ui/tooltip';
import { toast } from 'sonner';
import { DashboardInsights } from './components/charts/DashboardInsights';
import { getTimeOfDayGradient } from '@/lib/colors/getTimeOfDayGradient';
import { ExperimentDropdowns } from './components/dropdowns/ExperimentDropdowns';
import { AgentDropdown } from './components/dropdowns/AgentDropdown';
import { AgentVersionDropdowns } from './components/dropdowns/AgentVersionDropdowns';
import { DashboardMultiSelectBarChart } from './components/charts/DashboardMultiSelectBarChart';
import { DashboardDistributionTable } from './components/charts/DashboardDistributionTable';
import { DashboardLineChart } from './components/charts/DashboardLineChart';
import { DashboardPieChart } from './components/charts/DashboardPieChart';
import { DashboardMetric } from './components/charts/DashboardMetric';
import ExpandableActionButton from './components/ExpandableActionButton';
import { IntentsDrilldownBreadcrumb } from './components/IntentsDrilldownBreadcrumb';
import { useRouter } from 'next/navigation';
import { useTickets } from '@/app/(dashboard)/tickets/hooks/useTicketsTable';
import { IntentsDrilldownClickData } from '@/types/comparison';
import { useSalesTargets } from './hooks/useSalesTargets';
import { isXtdBoundaryTimeRange } from '@/lib/dates/timePeriodMatching';

// Type assertion needed due to React 18 incompatibility with WidthProvider's HOC types.
// See: https://github.com/react-grid-layout/react-grid-layout/issues/2117
const ResponsiveGridLayout = WidthProvider(Responsive) as React.ComponentType<
  ResponsiveProps & WidthProviderProps
>;

const Dashboard = () => {
  const { user } = useAuthInfo();
  const userFirstName = user?.firstName;
  const [isEditMode, setIsEditMode] = useState<boolean>(false);
  const [selectedChart, setSelectedChart] = useState<ChartsFormat | null>(null);
  const { isOpen: isCreateItemDialogOpen, toggleDialogue: toggleIsCreateItemDialogueOpen } =
    useCreateDashboardModalState();
  const router = useRouter();
  const { handleFilterTicketsTableFromMetric } = useTickets();
  const [drilldownPath, setDrilldownPath] = useAtom(intentsDrilldownPathAtom);

  // Reset edit mode when leaving the page
  useEffect(() => {
    return () => {
      setIsEditMode(false);
    };
  }, []);

  const orgConfigs = useAtomValue(orgConfigsAtom);
  const [selectedViewId, setSelectedViewId] = useAtom(selectedViewIdSyncAtom);
  const [globalTicketFilter, setGlobalTicketFilter] = useAtom(globalTicketFilterAtom);
  const [, syncUrl] = useAtom(globalUrlSyncAtom);
  const salesMode = useAtomValue(salesModeAtom);

  const {
    data: dashboardData,
    isLoading,
    isFetching,
    refetch,
    timezone,
  } = useDashboardViewsWithData();

  // Use sales targets hook to process data when sales mode is enabled
  const data = useSalesTargets(salesMode, dashboardData);

  const { openDropdown, handleDropdownOpen, handleDropdownClose } = useDashboard();
  const activeTeamId = useActiveTeamHeader();
  const { saveLayout } = useSaveLayout(selectedViewId || '', isEditMode);

  const [currentLayout, setCurrentLayout] = useState<Layout[]>([]);
  const [isMediumChanging, setIsMediumChanging] = useState(false);

  const [ticketFilter, setTicketFilter] = useAtom(ticketsTicketFilterAtom);

  // Reset layout when team changes to prevent showing charts with invalid layout
  useEffect(() => {
    setCurrentLayout([]);
  }, [activeTeamId]);

  // Single effect to handle all view selection logic
  useEffect(() => {
    // Get available views
    const availableViews = orgConfigs?.dashboard_views || [];
    if (!availableViews.length) return;

    // Check URL first
    const params = new URLSearchParams(window.location.search);
    const viewFromUrl = params.get('view');

    // Check local storage
    const viewFromStorage = localStorage.getItem('dashboard_view_id');
    const storageView = availableViews.find((v) => v.id === viewFromStorage);
    const isStorageValid =
      !storageView || storageView.ticket_medium === globalTicketFilter.ticket_medium;

    let newViewId: string | undefined;

    if (
      viewFromUrl &&
      availableViews.find(
        (v) => v.id === viewFromUrl && v.ticket_medium === globalTicketFilter.ticket_medium,
      )
    ) {
      newViewId = viewFromUrl;
    } else if (
      viewFromStorage &&
      isStorageValid &&
      (storageView || viewFromStorage === selectedViewId)
    ) {
      newViewId = viewFromStorage;
    } else {
      // Fall back to first view for current medium, or any view as final fallback
      const viewForMedium = availableViews.find(
        (v) => v.ticket_medium === globalTicketFilter.ticket_medium,
      );
      newViewId = viewForMedium?.id || availableViews[0]?.id;
    }

    // Update everything if we have a new view
    if (newViewId && newViewId !== selectedViewId) {
      setSelectedViewId(newViewId);
      setGlobalTicketFilter((prev) => ({
        ...prev,
        dashboard_view_id: newViewId,
      }));
      localStorage.setItem('dashboard_view_id', newViewId);
      syncUrl(null);
    }
  }, [
    orgConfigs?.dashboard_views,
    selectedViewId,
    setGlobalTicketFilter,
    syncUrl,
    globalTicketFilter.ticket_medium,
  ]);

  const handleViewChange = React.useCallback(
    (value: string) => {
      setIsEditMode(false);
      setSelectedViewId(value);
      setCurrentLayout([]);

      // Clear drill-down filters when switching views to ensure view independence
      setGlobalTicketFilter((prev) => {
        const { intents, sub_intents, ...newFilter } = prev;
        return { ...newFilter, dashboard_view_id: value };
      });

      // Also clear the drill-down path immediately for faster breadcrumb clearing
      setDrilldownPath([]);

      localStorage.setItem('dashboard_view_id', value);
      syncUrl(null);
    },
    [setGlobalTicketFilter, syncUrl, setSelectedViewId, setDrilldownPath],
  );

  // Check and reset time range only when mounting the component
  useEffect(() => {
    if (globalTicketFilter.time_range.lookback === DateRangeValue.CUSTOM) {
      const timeDiff =
        globalTicketFilter.time_range.end_time - globalTicketFilter.time_range.start_time;
      const oneDayInMs = 24 * 60 * 60 * 1000;
      const isXtdBoundaryRange = isXtdBoundaryTimeRange(
        globalTicketFilter.time_range.start_time,
        globalTicketFilter.time_range.end_time,
      );

      if (timeDiff < oneDayInMs && !isXtdBoundaryRange) {
        const oneWeekAgo = Date.now() - 7 * oneDayInMs;
        setGlobalTicketFilter((prev) => ({
          ...prev,
          time_range: {
            start_time: oneWeekAgo,
            end_time: Date.now(),
            lookback: DateRangeValue.LAST_1_WEEK,
            timezone: timezone,
          },
        }));
        setTicketFilter((prev) => ({
          ...prev,
          time_range: {
            start_time: oneWeekAgo,
            end_time: Date.now(),
            lookback: DateRangeValue.LAST_1_WEEK,
            timezone: timezone,
          },
        }));
      }
    }
  }, []);

  useEffect(() => {
    if (data?.charts && !isLoading && !isMediumChanging && currentLayout.length === 0) {
      const initialLayout = data.charts.map((chart: Chart) => ({
        i: chart.id.toString(),
        x: chart.position.xPos,
        y: chart.position.yPos,
        w: chart.position.xSpan,
        h: chart.position.ySpan,
        minH: VISUAL_CHART_TYPES.has(chart.type)
          ? 5
          : MEDIUM_DASHBOARD_TYPES.has(chart.type)
            ? 3
            : SMALL_DASHBOARD_TYPES.has(chart.type)
              ? 2
              : 3,
        minW: MEDIUM_DASHBOARD_TYPES.has(chart.type)
          ? 4
          : SMALL_DASHBOARD_TYPES.has(chart.type)
            ? 2
            : 3,
      }));
      setCurrentLayout(initialLayout);
    }
  }, [data, isLoading, isMediumChanging, currentLayout.length]);

  useEffect(() => {
    const handleVisibilityChange = () => {
      if (document.visibilityState === 'visible') {
        refetch();
      }
    };

    document.addEventListener('visibilitychange', handleVisibilityChange);
    return () => {
      document.removeEventListener('visibilitychange', handleVisibilityChange);
    };
  }, [refetch]);

  // Effect to handle ticket medium changes
  useEffect(() => {
    const handleMediumChange = async () => {
      setIsEditMode(false);
      setIsMediumChanging(true);
      setCurrentLayout([]);

      const params = new URLSearchParams(window.location.search);
      const viewFromUrl = params.get('view');

      // Auto-pick a compatible view when switching ticket mediums
      // Check if URL view is compatible with new medium, otherwise pick a new one
      const availableViews = orgConfigs?.dashboard_views || [];
      const urlView = viewFromUrl ? availableViews.find((v) => v.id === viewFromUrl) : null;
      const urlViewCompatible =
        urlView && urlView.ticket_medium === globalTicketFilter.ticket_medium;

      if (!urlViewCompatible) {
        const matchingView = availableViews.find(
          (view) => view.ticket_medium === globalTicketFilter.ticket_medium,
        );
        // Use medium-specific view if available, otherwise fallback to first view
        const newViewId = matchingView?.id || availableViews[0]?.id;
        if (newViewId) {
          setSelectedViewId(newViewId);
          localStorage.setItem('dashboard_view_id', newViewId);
          syncUrl(null); // Update URL to sync with new view
        }
      }

      await refetch();
      setIsMediumChanging(false);
    };

    handleMediumChange();
  }, [globalTicketFilter.ticket_medium, orgConfigs?.dashboard_views, refetch]);

  // Add effect to sync view ID with global filter
  useEffect(() => {
    if (selectedViewId) {
      setGlobalTicketFilter((prev) => ({
        ...prev,
        dashboard_view_id: selectedViewId,
      }));
    }
  }, [selectedViewId, setGlobalTicketFilter]);

  useEffect(() => {
    if (orgConfigs?.ticket_mediums?.includes(globalTicketFilter.ticket_medium)) {
      syncUrl(null);
    } else if ((orgConfigs?.ticket_mediums?.length ?? 0) > 0) {
      setGlobalTicketFilter((prevState) => ({
        ...prevState,
        ticket_medium: orgConfigs?.ticket_mediums?.[0] as TicketMedium,
      }));
    }
  }, [
    globalTicketFilter.ticket_medium,
    globalTicketFilter.time_range,
    orgConfigs.ticket_mediums,
    syncUrl,
    setGlobalTicketFilter,
  ]);

  const availableTicketMediums = orgConfigs?.ticket_mediums || [];

  // Check if current view is Intents Drill Down
  const currentView = orgConfigs?.dashboard_views?.find((v) => v.id === selectedViewId);
  // Prefer backend response name (fresh), fall back to orgConfigs

  const isIntentsDrilldownView =
    data?.name === INTENTS_DRILLDOWN_VIEW_NAME || currentView?.name === INTENTS_DRILLDOWN_VIEW_NAME;

  // Check if view is scoped to a specific agent template
  const viewScopedAgent = React.useMemo(
    () => getViewScopedAgent(currentView, orgConfigs),
    [currentView, orgConfigs],
  );

  // Update globalTicketFilter when view is scoped to an agent
  // With union logic, we simply add the agent filter without clearing others
  useEffect(() => {
    const currentAgentTemplateId = viewScopedAgent?.template_id;

    if (currentAgentTemplateId) {
      setGlobalTicketFilter((prev) => ({
        ...prev,
        selected_agent_template_id: currentAgentTemplateId,
      }));
    } else {
      // Clear selected_agent_template_id when view is not scoped
      setGlobalTicketFilter((prev) => {
        const { selected_agent_template_id, ...rest } = prev;
        return rest;
      });
    }
  }, [viewScopedAgent?.template_id]);

  // Handle clearing the drill-down path
  const handleClearDrilldownPath = useCallback(() => {
    setDrilldownPath([]);
    // Update the global filter to remove intent filters immediately for faster response
    setGlobalTicketFilter((prev) => {
      const { intents, sub_intents, ...newFilter } = prev;
      return newFilter;
    });
    // Refetch data with cleaned filters
    refetch();
  }, [setDrilldownPath, setGlobalTicketFilter, refetch]);

  // Reset drill-down path and clear filters when changing away from drill-down view
  useEffect(() => {
    if (!isIntentsDrilldownView && drilldownPath?.length > 0) {
      // Clear both the path and filters for faster breadcrumb clearing
      setDrilldownPath([]);
      setGlobalTicketFilter((prev) => {
        const { intents, sub_intents, ...newFilter } = prev;
        return newFilter;
      });
    }
  }, [isIntentsDrilldownView, drilldownPath?.length, setDrilldownPath, setGlobalTicketFilter]);

  // Custom click handler for the Intents Drill Down view
  const handleIntentsDrilldownClick = useCallback(
    async (clickData: IntentsDrilldownClickData) => {
      if (!isIntentsDrilldownView) return;

      // Extract the intent or subintent from the click data
      const intents = clickData?.intents || [];
      const subIntents = clickData?.sub_intents || [];
      const legendKey = clickData?.__legend_key__;
      const isFilteredLegend = isFilteredLabel(legendKey);
      const intentsFromPayload = stripFilteredFromArray(intents);
      const subIntentsFromPayload = stripFilteredFromArray(subIntents);
      // If payload doesn't include arrays, synthesize from legend key depending on level
      const synthesizedIntents =
        intentsFromPayload.length === 0 &&
        legendKey &&
        !isFilteredLegend &&
        drilldownPath?.length === 0
          ? [legendKey]
          : intentsFromPayload;
      const synthesizedSubIntents =
        subIntentsFromPayload.length === 0 &&
        legendKey &&
        !isFilteredLegend &&
        drilldownPath?.length > 0
          ? [legendKey]
          : subIntentsFromPayload;

      let newFilter = { ...globalTicketFilter };

      if (drilldownPath?.length === 0 && synthesizedIntents.length > 0) {
        // First level: clicking on an intent
        const clickedIntent = synthesizedIntents[0];
        setDrilldownPath([clickedIntent]);
        newFilter.intents = [clickedIntent];
      } else if (drilldownPath?.length > 0 && synthesizedSubIntents.length > 0) {
        // Subsequent levels: clicking on a subintent
        const clickedSubIntent = synthesizedSubIntents[0];

        const isCollapsed = isFilteredLabel(legendKey) || isFilteredLabel(clickedSubIntent);

        // If the legend represents a collapsed "Filtered:" series, navigate using the existing path
        if (isCollapsed) {
          const ticketFilter = {
            intents: drilldownPath.slice(0, 1),
            sub_intents: drilldownPath.slice(1),
            time_range: globalTicketFilter.time_range,
            ticket_medium: globalTicketFilter.ticket_medium,
          };
          handleFilterTicketsTableFromMetric(ticketFilter);
          return;
        }

        // Update drilldown path first to maintain correct order (ignore sentinel labels)
        const newDrilldownPath = drilldownPath.includes(clickedSubIntent)
          ? drilldownPath
          : [...drilldownPath, clickedSubIntent];

        // Use drilldown path to maintain positional semantics (required by backend)
        newFilter.intents = newDrilldownPath.slice(0, 1); // First item is always intent
        newFilter.sub_intents = stripFilteredFromArray(newDrilldownPath.slice(1));

        // Update breadcrumb path if we added a new sub_intent
        if (!drilldownPath.includes(clickedSubIntent)) {
          setDrilldownPath(newDrilldownPath);
        }
      } else {
        // No more levels to drill down - navigate to tickets
        // Use the current drill-down path to maintain positional semantics
        const ticketFilter = {
          intents: drilldownPath.slice(0, 1), // First item is always intent
          sub_intents: stripFilteredFromArray(drilldownPath.slice(1)), // Rest are sub_intents in positional order
          time_range: globalTicketFilter.time_range,
          ticket_medium: globalTicketFilter.ticket_medium,
        };
        handleFilterTicketsTableFromMetric(ticketFilter);
        return;
      }

      // Update global filter; query hook will refetch automatically on atom change
      setGlobalTicketFilter(newFilter);
    },
    [
      isIntentsDrilldownView,
      drilldownPath,
      globalTicketFilter,
      setDrilldownPath,
      setGlobalTicketFilter,
      handleFilterTicketsTableFromMetric,
    ],
  );

  const renderStatSkeletons = () => {
    return (
      <>
        <div className="col-span-1" style={{ height: 100 }}>
          <ChartSkeleton
            className="h-[100px] w-full rounded-xl"
            secondaryClassName="bg-gradient-to-t from-slate-500/10 to-transparent backdrop-blur-xl"
          />
        </div>
        <div className="col-span-1" style={{ height: 100 }}>
          <ChartSkeleton
            className="h-[100px] w-full rounded-xl bg-background-secondary"
            secondaryClassName="bg-gradient-to-t from-slate-500/10 to-transparent backdrop-blur-xl"
          />
        </div>
        <div className="col-span-1" style={{ height: 100 }}>
          <ChartSkeleton
            className="h-[100px] w-full rounded-xl bg-background-secondary"
            secondaryClassName="bg-gradient-to-t from-slate-500/10 to-transparent backdrop-blur-xl"
          />
        </div>
      </>
    );
  };

  // Render chart skeletons
  const renderChartSkeletons = () => {
    return (
      <>
        <div className="md:col-span-1" style={{ minHeight: 550 }}>
          <ChartSkeleton
            minHeight={550}
            secondaryClassName="bg-gradient-to-t from-slate-500/10 to-transparent backdrop-blur-xl"
          />
        </div>
        <div className="md:col-span-1" style={{ minHeight: 550 }}>
          <ChartSkeleton
            minHeight={550}
            secondaryClassName="bg-gradient-to-t from-slate-500/10 to-transparent backdrop-blur-xl"
          />
        </div>
        <div className="md:col-span-1" style={{ minHeight: 550 }}>
          <ChartSkeleton
            minHeight={550}
            secondaryClassName="bg-gradient-to-t from-slate-500/10 to-transparent backdrop-blur-xl"
          />
        </div>
        <div className="md:col-span-1" style={{ minHeight: 550 }}>
          <ChartSkeleton
            minHeight={550}
            secondaryClassName="bg-gradient-to-t from-slate-500/10 to-transparent backdrop-blur-xl"
          />
        </div>
      </>
    );
  };
  const handleCloseChartModal = useCallback(() => {
    toggleIsCreateItemDialogueOpen();
    setSelectedChart(null);
  }, [setSelectedChart, toggleIsCreateItemDialogueOpen]);

  const [gradientClass, setGradientClass] = useState(getTimeOfDayGradient());

  useEffect(() => {
    // Update gradient every minute
    const interval = setInterval(() => {
      setGradientClass(getTimeOfDayGradient());
    }, 60000);

    return () => clearInterval(interval);
  }, []);

  return (
    <div className="h-full overflow-y-auto">
      <PageContainer gradientClass={gradientClass}>
        {/* Welcome Header */}
        <div className="flex items-center mb-4 mt-2">
          <PageHeader title={generateWelcomeMessage(userFirstName)} headerClassName={'text-3xl'} />
        </div>

        {/* Sticky Controls Header */}
        <header
          className="sticky top-0 z-10 -mx-6 bg-background/95 backdrop-blur-md border-b border-border mb-4"
          role="banner"
        >
          <div className="flex flex-wrap items-center justify-between gap-4 py-4 px-6">
            {/* Left side - Dashboard title and edit controls */}
            <div className="flex items-center gap-4 flex-shrink-0">
              <DashboardViewPicker
                value={selectedViewId}
                onChange={handleViewChange}
                options={
                  orgConfigs?.dashboard_views?.filter(
                    (view) => view.ticket_medium === globalTicketFilter.ticket_medium,
                  ) || []
                }
                isLoading={isLoading}
                ticketMedium={globalTicketFilter.ticket_medium as TicketMedium}
              />
              {isIntentsDrilldownView ? (
                <IntentsDrilldownBreadcrumb onClearPath={handleClearDrilldownPath} />
              ) : (
                <ExpandableActionButton
                  onEdit={() => {
                    setIsEditMode(!isEditMode);
                  }}
                  onCreate={() => {
                    setSelectedChart(null);
                    toggleIsCreateItemDialogueOpen();
                  }}
                  isVisible={true}
                  isEditMode={isEditMode}
                />
              )}
            </div>

            {/* Right side - Time filters and view picker */}
            <div className="flex items-center gap-2 flex-shrink-0">
              {availableTicketMediums?.length > 1 && (
                <FilterDropdown
                  label="Medium"
                  options={availableTicketMediums}
                  selectedOptions={[globalTicketFilter?.ticket_medium || '']}
                  onOptionToggle={(ticketMedium) => {
                    // Reset showAllTicketTypes here as well for redundancy
                    setIsEditMode(false);
                    setCurrentLayout([]);
                    // Clear drill-down path when switching mediums
                    setDrilldownPath([]);
                    setGlobalTicketFilter((prevState) => {
                      const { intents, sub_intents, ...cleanState } = prevState;
                      return {
                        ...cleanState,
                        ticket_medium: ticketMedium as TicketMedium,
                        experiment_ids: [],
                        agent_versions: [],
                      };
                    });
                    setTicketFilter({
                      ...DEFAULT_TICKETS_TABLE_FILTER,
                      time_range: globalTicketFilter.time_range,
                      ticket_medium: ticketMedium as TicketMedium,
                    });
                  }}
                  allowMultiple={false}
                  selectAllOption={false}
                  openDropdown={openDropdown}
                  handleDropdownOpen={handleDropdownOpen}
                  handleDropdownClose={handleDropdownClose}
                  loading={isLoading}
                  showSelectedValue={true}
                  showSearch={false}
                  onlyOption={availableTicketMediums?.length === 1}
                  triggerClassName="px-3"
                />
              )}
              <DatePickerDemo
                key={globalTicketFilter.time_range.lookback}
                dateRange={globalTicketFilter.time_range.lookback}
                handleDateRangeChange={(value) => {
                  if (value === 'none') return;
                  setIsEditMode(false);
                  const start_time = DATE_RANGE_VALUE_TO_FILTER[value];

                  setGlobalTicketFilter((currentFilters) => ({
                    ...currentFilters,
                    time_range: {
                      start_time,
                      end_time: Date.now(),
                      lookback: value,
                      timezone: timezone,
                    },
                  }));
                  setTicketFilter({
                    ...DEFAULT_TICKETS_TABLE_FILTER,
                    ticket_medium: globalTicketFilter.ticket_medium,
                    time_range: {
                      start_time,
                      end_time: Date.now(),
                      lookback: value,
                      timezone: timezone,
                    },
                  });
                }}
                fromDate={new Date(globalTicketFilter.time_range.start_time)}
                toDate={new Date(globalTicketFilter.time_range.end_time)}
                setFromDate={(newValue) => {
                  if (!newValue) return;
                  setGlobalTicketFilter((currentFilters) => ({
                    ...currentFilters,
                    time_range: {
                      lookback: DateRangeValue.CUSTOM,
                      start_time: newValue.getTime(),
                      end_time: currentFilters.time_range.end_time,
                      timezone: currentFilters.time_range.timezone,
                    },
                  }));
                  setTicketFilter({
                    ...DEFAULT_TICKETS_TABLE_FILTER,
                    ticket_medium: globalTicketFilter.ticket_medium,
                    time_range: {
                      lookback: DateRangeValue.CUSTOM,
                      start_time: newValue.getTime(),
                      end_time: globalTicketFilter.time_range.end_time,
                      timezone: timezone,
                    },
                  });
                }}
                setToDate={(newValue) => {
                  if (!newValue) return;
                  setGlobalTicketFilter((currentFilters) => ({
                    ...currentFilters,
                    time_range: {
                      lookback: DateRangeValue.CUSTOM,
                      start_time: currentFilters.time_range.start_time,
                      end_time: newValue?.getTime(),
                      timezone: currentFilters.time_range.timezone,
                    },
                  }));
                  setTicketFilter({
                    ...DEFAULT_TICKETS_TABLE_FILTER,
                    ticket_medium: globalTicketFilter.ticket_medium,
                    time_range: {
                      lookback: DateRangeValue.CUSTOM,
                      start_time: globalTicketFilter.time_range.start_time,
                      end_time: newValue?.getTime(),
                      timezone: timezone,
                    },
                  });
                }}
                allowedDateRanges={dateRangeLookbackList as DateRangeValue[]}
                showSearch={false}
                isLoading={isLoading}
              />
              {viewScopedAgent ? (
                <div className="h-8 px-3 bg-secondary/50 text-xs rounded-md border border-border flex items-center gap-1">
                  <span className="text-muted-foreground">Agent: </span>
                  <span className="font-medium">{viewScopedAgent.name}</span>
                </div>
              ) : (
                <AgentDropdown
                  globalTicketFilter={globalTicketFilter}
                  setGlobalTicketFilter={setGlobalTicketFilter}
                  openDropdown={openDropdown}
                  handleDropdownOpen={handleDropdownOpen}
                  handleDropdownClose={handleDropdownClose}
                  isLoading={isLoading}
                  setIsEditMode={setIsEditMode}
                />
              )}
              <AgentVersionDropdowns
                globalTicketFilter={globalTicketFilter}
                setGlobalTicketFilter={setGlobalTicketFilter}
                openDropdown={openDropdown}
                handleDropdownOpen={handleDropdownOpen}
                handleDropdownClose={handleDropdownClose}
                isLoading={isLoading}
                setIsEditMode={setIsEditMode}
              />
              <ExperimentDropdowns
                globalTicketFilter={globalTicketFilter}
                setGlobalTicketFilter={setGlobalTicketFilter}
                openDropdown={openDropdown}
                handleDropdownOpen={handleDropdownOpen}
                handleDropdownClose={handleDropdownClose}
                isLoading={isLoading}
                setIsEditMode={setIsEditMode}
              />
            </div>
          </div>
        </header>
        {isLoading ||
        !data ||
        !data.updated_at ||
        (data?.charts?.length > 0 && currentLayout.length === 0) ? (
          <div>
            <div className="grid grid-cols-1 md:grid-cols-3 gap-2 mb-2">
              {renderStatSkeletons()}
            </div>
            <div className="grid grid-cols-1 md:grid-cols-2 gap-2">{renderChartSkeletons()}</div>
          </div>
        ) : data?.charts && data.charts.length > 0 && currentLayout.length > 0 ? (
          <div>
            <ResponsiveGridLayout
              className="layout"
              containerPadding={[0, 16]}
              margin={[16, 16]}
              layouts={{
                sm: currentLayout,
                xxs: currentLayout.map((v) => ({
                  ...v,
                  isResizable: false,
                  isDraggable: false,
                  w: 1,
                })),
              }}
              breakpoints={{ sm: 768, xxs: 0 }}
              cols={{ sm: 12, xxs: 1 }}
              rowHeight={ROW_SIZE}
              isDraggable={isEditMode}
              isResizable={isEditMode}
              compactType="vertical"
              preventCollision={false}
              useCSSTransforms={false}
              onLayoutChange={(_layout, layouts) => {
                if (!isEditMode) return;
                if (layouts.sm) {
                  setCurrentLayout(layouts.sm);
                }
                saveLayout(layouts);
              }}
              draggableHandle={isEditMode ? '.drag-handle' : ''}
              resizeHandle={isEditMode ? <CustomResizeHandle /> : null}
            >
              {data?.charts?.map((chart: Chart) => {
                const layoutItem = currentLayout?.find((l) => l?.i === chart?.id?.toString());
                // Skip rendering if we don't have a valid layout item
                if (!layoutItem) return null;

                const height = getChartHeight(layoutItem);
                let chartComponent: React.ReactNode = null;
                // Find the matching charts_format entry
                const chartFormat = data.charts_format?.find((f) => f.id === chart.id);
                switch (chart.type) {
                  case DashboardChart.PERCENTAGE:
                  case DashboardChart.TOTAL:
                  case DashboardChart.AVERAGE:
                  case DashboardChart.P50:
                  case DashboardChart.P90:
                  case DashboardChart.P95:
                    chartComponent = (
                      <DashboardMetric
                        type={chart.type as DashboardChart}
                        chart={{
                          ...chart.data,
                          comparison_data: chart.comparison_data,
                          filters: chartFormat?.filters,
                        }}
                      />
                    );
                    break;
                  case DashboardChart.BAR:
                    chartComponent = (
                      <DashboardMultiSelectBarChart
                        chart={chart.data}
                        title={chart.title}
                        isShowLegend={chart.is_show_legend}
                        isHorizontal
                        height={height}
                        comparisonData={chart.comparison_data}
                      />
                    );
                    break;
                  case DashboardChart.PIE:
                    chartComponent = (
                      <DashboardPieChart
                        chart={chart.data}
                        title={chart.title}
                        isShowLegend={chart.is_show_legend}
                        height={height}
                        gauge={true}
                        comparisonData={chart.comparison_data}
                      />
                    );
                    break;
                  case DashboardChart.LINE:
                    chartComponent = (
                      <DashboardLineChart
                        chart={chart.data}
                        title={chart.title}
                        isShowLegend={chart.is_show_legend}
                        height={height}
                        comparisonData={chart.comparison_data}
                      />
                    );
                    break;
                  case DashboardChart.DISTRIBUTION_TABLE:
                    // For the Intents Drill Down view, when there is no data,
                    // render an empty placeholder to preserve grid sizing. This
                    // avoids a mount/unmount width race when the chart reappears.
                    if (
                      isIntentsDrilldownView &&
                      (!chart?.data?.chart_data || chart.data.chart_data.length === 0)
                    ) {
                      chartComponent = (
                        <div className="h-full w-full" style={{ minHeight: height }} />
                      );
                    } else {
                      chartComponent = (
                        <DashboardDistributionTable
                          chart={chart.data}
                          title={chart.title}
                          // Don't pass height - let it fill container with 100%
                          disableClick={isIntentsDrilldownView}
                          comparisonData={chart.comparison_data}
                        />
                      );
                    }
                    break;
                  case DashboardChart.COLUMN:
                    chartComponent = (
                      <DashboardMultiSelectBarChart
                        chart={chart.data}
                        title={chart.title}
                        isShowLegend={chart.is_show_legend}
                        height={height}
                        comparisonData={chart.comparison_data}
                        collapseLegendOnExhaustion={true}
                        isIntentsDrilldown={isIntentsDrilldownView}
                        onLegendClick={
                          isIntentsDrilldownView ? handleIntentsDrilldownClick : undefined
                        }
                      />
                    );
                    break;
                  case DashboardChart.INSIGHTS:
                    chartComponent = (
                      <DashboardInsights
                        chart={chart.data}
                        isIntentsDrilldown={isIntentsDrilldownView}
                      />
                    );
                    break;
                  default:
                    console.error(`Unknown chart type: ${(chart as Chart).type}`);
                    chartComponent = null;
                }
                if (chartComponent) {
                  return (
                    <div className="relative h-full" key={chart.id.toString()}>
                      {isEditMode && (
                        <div className="drag-handle items-center justify-center absolute top-[20px] right-4 cursor-grab z-10 flex">
                          {chart.type !== DashboardChart.INSIGHTS && !isIntentsDrilldownView && (
                            <PencilIcon
                              className={`text-gray-400 hover:text-gray-200 cursor-pointer transition-colors mr-2`}
                              onClick={() => {
                                const chartsFormat = data?.charts_format?.find(
                                  (c) => c.id === chart.id,
                                );
                                if (!chartsFormat) {
                                  toast.error('Error editing chart. Please try later.');
                                  return;
                                }
                                setSelectedChart(chartsFormat);
                                toggleIsCreateItemDialogueOpen();
                              }}
                              size={14}
                            />
                          )}
                          <GripIcon
                            size={18}
                            className="text-gray-400 hover:text-gray-200 group-hover:opacity-100 "
                          />
                        </div>
                      )}
                      {chartComponent}
                    </div>
                  );
                }
                return null;
              })}
            </ResponsiveGridLayout>
          </div>
        ) : (
          <div className="flex flex-col items-center justify-center py-16">
            <div className="text-center space-y-2 max-w-md">
              <h3 className="text-xl font-semibold text-foreground">No charts yet</h3>
              <p className="text-sm text-muted-foreground">
                Add a chart to get started with your dashboard analytics
              </p>
            </div>
          </div>
        )}
        {isCreateItemDialogOpen && selectedViewId && (
          <CustomDashboardItemDialogue
            isOpen={isCreateItemDialogOpen}
            onClose={handleCloseChartModal}
            viewId={selectedViewId}
            selectedChart={selectedChart}
          />
        )}
      </PageContainer>
    </div>
  );
};

export default Dashboard;
