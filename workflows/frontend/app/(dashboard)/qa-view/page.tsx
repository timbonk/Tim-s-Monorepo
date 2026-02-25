'use client';

import React, { useRef, useCallback } from 'react';
import PageContainer from '@/components/containers/PageContainer';
import { AuthRole } from '@/types/auth';
import { withProtectedRoute } from '@/hooks/auth/withProtectedRoute';
import { useAtom, useSetAtom, useAtomValue } from 'jotai';
import { globalTicketFilterAtom, salesModeAtom } from '@/jotai/dashboard';
import { ticketsTicketFilterAtom } from '@/jotai/tickets';
import { qaViewFilterAtom, qaViewTabAtom, qaViewDrilldownFlagAtom } from '@/jotai/qa';
import { orgConfigsAtom } from '@/jotai/auth';
import { QAMetricsGrid } from './components/QAMetricsGrid';
import { QAMetricDrilldown } from './components/QAMetricDrilldown';
import { QAFlagType, getFlagConfig, QA_FLAG_TO_CHART_TITLE } from './constants';
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs';
import QARubricsTab from '../qa/components/qa-rubrics-tab';
import { DatePickerDemo, DateRangeValue } from '@/components/ui/date-range-picker';
import { DATE_RANGE_VALUE_TO_FILTER, DEFAULT_TICKETS_TABLE_FILTER } from '../dashboard/constants';
import { FilterPanelComponent } from '../tickets/components/tickets-table/components/filter-panel';
import { TicketMedium } from '../dashboard/types';
import { ChevronRight } from 'lucide-react';
import { DEFAULT_TIMEZONE } from '@/utils/constants';
import { useActiveTeamHeader } from '@/hooks/useTeams';
import { useQADashboardView, useQADashboardCharts, useQAMetrics } from './hooks/useQADashboard';
import { useSalesTargetsQACharts, useSalesTargetsQAMetrics } from './hooks/useSalesTargetsQA';
import { ChartSkeleton } from '@/components/charts/components/ChartSkeleton';
import { DashboardLineChart } from '../dashboard/components/charts/DashboardLineChart';
import { ROW_SIZE, getChartHeight } from '../dashboard/components/charts/chartUtils';
import { useFilters } from '../tickets/page.state';
import FilterDropdown from '@/components/ui/FilterDropdown';
import { parseQAViewURLParams, QAViewTab } from '@/lib/urlParams/qaViewUrlParams';
import { serializeDashboardFilterToURLParams } from '@/lib/urlParams/ticketFilterUrlParams';

const QAViewPage: React.FC = () => {
  // Atoms for tab and drilldown state
  const [currentTab, setCurrentTab] = useAtom(qaViewTabAtom);
  const [drilldownFlag, setDrilldownFlag] = useAtom(qaViewDrilldownFlagAtom);
  const [openDropdown, setOpenDropdown] = React.useState<string | null>(null);

  // Track if we're updating from URL to prevent circular updates
  const isUpdatingFromUrlRef = useRef(false);

  // Other atoms
  const [globalTicketFilter, setGlobalTicketFilter] = useAtom(globalTicketFilterAtom);
  const [qaViewFilter, setQAViewFilter] = useAtom(qaViewFilterAtom);
  const setTicketsFilter = useSetAtom(ticketsTicketFilterAtom);
  const activeTeamId = useActiveTeamHeader();
  const salesMode = useAtomValue(salesModeAtom);
  const orgConfigs = useAtomValue(orgConfigsAtom);
  const availableTicketMediums = orgConfigs?.ticket_mediums || [];

  // Restore state from URL params
  const restoreStateFromUrl = React.useCallback(() => {
    const params = new URLSearchParams(window.location.search);
    const { activeTab, drilldownFlag: flagFromUrl, globalFilter } = parseQAViewURLParams(params);

    setCurrentTab(activeTab);
    setDrilldownFlag(flagFromUrl);

    if (Object.keys(globalFilter).length > 0) {
      setGlobalTicketFilter((prev) => ({ ...prev, ...globalFilter }));
    }
  }, [setCurrentTab, setDrilldownFlag, setGlobalTicketFilter]);

  // Initialize from URL on mount
  React.useEffect(() => {
    isUpdatingFromUrlRef.current = true;
    restoreStateFromUrl();
  }, [restoreStateFromUrl]);

  // Sync state changes to URL
  React.useEffect(() => {
    if (isUpdatingFromUrlRef.current) {
      isUpdatingFromUrlRef.current = false;
      return;
    }

    if (typeof window === 'undefined' || document.readyState !== 'complete') {
      return;
    }

    // Capture pathname now, not when RAF executes (user may navigate away)
    const pathname = window.location.pathname;

    const rafId = requestAnimationFrame(() => {
      // Verify we're still on the same page
      if (window.location.pathname !== pathname) return;

      const newParams = serializeDashboardFilterToURLParams(globalTicketFilter);

      if (currentTab === QAViewTab.OVERVIEW) {
        newParams.delete('tab');
      } else {
        newParams.set('tab', currentTab);
      }

      if (drilldownFlag) {
        newParams.set('flag', drilldownFlag);
      } else {
        newParams.delete('flag');
      }

      const newParamsString = newParams.toString();
      const currentParamsString = new URLSearchParams(window.location.search).toString();

      // Only update URL if it actually changed
      if (newParamsString !== currentParamsString) {
        window.history.pushState(
          {},
          '',
          `${pathname}${newParamsString ? `?${newParamsString}` : ''}`,
        );
      }
    });

    return () => cancelAnimationFrame(rafId);
  }, [
    currentTab,
    drilldownFlag,
    globalTicketFilter.ticket_medium,
    globalTicketFilter.dashboard_view_id,
    globalTicketFilter.time_range.start_time,
    globalTicketFilter.time_range.end_time,
    globalTicketFilter.time_range.lookback,
  ]);

  // Handle browser back/forward buttons
  React.useEffect(() => {
    const handlePopState = () => {
      isUpdatingFromUrlRef.current = true;
      restoreStateFromUrl();
    };

    window.addEventListener('popstate', handlePopState);
    return () => window.removeEventListener('popstate', handlePopState);
  }, [restoreStateFromUrl]);

  // Validate medium against org's available mediums
  React.useEffect(() => {
    if (availableTicketMediums.length === 0) return;

    if (!availableTicketMediums.includes(globalTicketFilter.ticket_medium)) {
      const validMedium = availableTicketMediums[0] as TicketMedium;
      setGlobalTicketFilter((prev) => ({
        ...prev,
        ticket_medium: validMedium,
      }));
      // Clear agents - they may not exist for the new medium
      setQAViewFilter((prev) => ({ ...prev, agents: undefined }));
      // Also sync tickets filter to prevent medium mismatch in drilldown
      setTicketsFilter((prev) => ({
        ...prev,
        ticket_medium: validMedium,
      }));
    }
  }, [
    globalTicketFilter.ticket_medium,
    availableTicketMediums,
    setGlobalTicketFilter,
    setQAViewFilter,
    setTicketsFilter,
  ]);

  // Handle flag click - navigate to drilldown tab
  const handleFlagClick = useCallback(
    (flagId: string) => {
      setDrilldownFlag(flagId as QAFlagType);
      setCurrentTab(QAViewTab.DRILLDOWN);
    },
    [setDrilldownFlag, setCurrentTab],
  );

  // Fetch available agents for dropdown
  const { data: filters, isLoading: isFiltersLoading } = useFilters();
  const availableAgents = filters?.unique_agents;

  // Data fetching - pass agents explicitly from qaViewFilter
  const { data: metricsData, isLoading: isMetricsLoading } = useQAMetrics(
    globalTicketFilter,
    qaViewFilter.agents,
    activeTeamId ?? null,
  );

  const { data: dashboardView, isLoading: isDashboardLoading } = useQADashboardView(
    activeTeamId ?? null,
    globalTicketFilter.ticket_medium || 'voice',
  );

  const { data: chartsData, isLoading: isChartsLoading } = useQADashboardCharts(
    dashboardView?.dashboard_view_id,
    globalTicketFilter,
    qaViewFilter.agents,
    activeTeamId ?? null,
  );

  // Override data when sales mode is active
  const salesTargetsCharts = useSalesTargetsQACharts(salesMode, chartsData);
  const salesTargetsMetrics = useSalesTargetsQAMetrics(salesMode, metricsData);

  const finalChartsData = salesMode ? salesTargetsCharts : chartsData;
  const finalMetricsData = salesMode ? salesTargetsMetrics : metricsData;

  const isLoading = salesMode ? false : isMetricsLoading || isDashboardLoading || isChartsLoading;

  // Sync agent filter to tickets atom when drilldown flag is set
  React.useEffect(() => {
    if (drilldownFlag) {
      setTicketsFilter((prev) => ({
        ...prev,
        agents: qaViewFilter.agents,
      }));
    }
  }, [qaViewFilter.agents, drilldownFlag, setTicketsFilter]);

  // Handle back button click - return to overview
  const handleBackToMetrics = useCallback(() => {
    setDrilldownFlag(null);
    setCurrentTab(QAViewTab.OVERVIEW);
  }, [setDrilldownFlag, setCurrentTab]);

  const handleDropdownOpen = (dropdownId: string) => {
    setOpenDropdown(dropdownId);
  };

  const handleDropdownClose = () => {
    setOpenDropdown(null);
  };

  const handleDateRangeChange = useCallback(
    (value: DateRangeValue) => {
      if (value === 'none') return;
      const start_time = DATE_RANGE_VALUE_TO_FILTER[value];

      setGlobalTicketFilter((currentFilters) => ({
        ...currentFilters,
        time_range: {
          start_time,
          end_time: Date.now(),
          lookback: value,
          timezone: DEFAULT_TIMEZONE,
        },
      }));
    },
    [setGlobalTicketFilter],
  );

  const handleTabChange = useCallback(
    (value: string) => {
      const newTab = value as QAViewTab;
      // Clear drilldown flag before changing tab to create atomic state change
      // This ensures only one history entry is created
      if (newTab !== QAViewTab.DRILLDOWN && drilldownFlag) {
        setDrilldownFlag(null);
      }
      setCurrentTab(newTab);
    },
    [setCurrentTab, drilldownFlag, setDrilldownFlag],
  );

  return (
    <PageContainer>
      <div className="flex flex-col overflow-hidden" style={{ height: 'calc(100vh - 32px)' }}>
        {/* Header with title and controls */}
        <div className="flex items-center justify-between mb-3 h-10">
          <div className="flex items-center">
            <span
              className={`text-xl font-semibold whitespace-nowrap ${
                drilldownFlag ? 'cursor-pointer hover:text-primary transition-colors' : ''
              }`}
              onClick={drilldownFlag ? handleBackToMetrics : undefined}
            >
              Automated Quality Assurance
            </span>
            {drilldownFlag && (
              <>
                <ChevronRight className="h-4 w-4 text-muted-foreground flex-shrink-0 mx-2 animate-in fade-in slide-in-from-left-2 duration-200" />
                <span className="text-xl font-semibold whitespace-nowrap animate-in fade-in slide-in-from-left-2 duration-200">
                  {getFlagConfig(drilldownFlag)?.label || ''}
                </span>
              </>
            )}
          </div>

          <div className="flex items-center gap-3 flex-shrink-0">
            {/* Filter Panel - shows active filters when in drilldown */}
            {drilldownFlag && <FilterPanelComponent />}

            {/* Medium Toggle - only show if multiple mediums available */}
            {availableTicketMediums?.length > 1 && (
              <FilterDropdown
                label="Medium"
                options={availableTicketMediums}
                selectedOptions={[globalTicketFilter?.ticket_medium || '']}
                onOptionToggle={(ticketMedium) => {
                  // Clear medium-specific filters when switching mediums
                  setGlobalTicketFilter((prevState) => {
                    const { intents, sub_intents, ...cleanState } = prevState;
                    return {
                      ...cleanState,
                      ticket_medium: ticketMedium as TicketMedium,
                      experiment_ids: [],
                      agent_versions: [],
                    };
                  });
                  // Clear agent filter - agents may differ between mediums
                  setQAViewFilter((prev) => ({ ...prev, agents: undefined }));
                  // Also update tickets filter to keep drilldown in sync
                  // Use functional update to avoid stale closure on time_range
                  setTicketsFilter((prev) => ({
                    ...DEFAULT_TICKETS_TABLE_FILTER,
                    time_range: prev.time_range,
                    ticket_medium: ticketMedium as TicketMedium,
                  }));
                }}
                allowMultiple={false}
                selectAllOption={false}
                openDropdown={openDropdown}
                handleDropdownOpen={handleDropdownOpen}
                handleDropdownClose={handleDropdownClose}
                loading={salesMode ? false : isMetricsLoading}
                showSelectedValue={true}
                showSearch={false}
                onlyOption={availableTicketMediums?.length === 1}
                triggerClassName="px-3"
              />
            )}

            {/* Agent Filter Dropdown */}
            <FilterDropdown
              triggerClassName="w-auto max-w-[280px] px-3"
              labelClassName="w-auto"
              disableTruncation={true}
              label={
                !availableAgents?.length && !isFiltersLoading ? 'No agents available' : 'Agent name'
              }
              options={
                availableAgents?.map((agent) => ({
                  label: agent.agent_name,
                  value: agent.agent_id,
                })) || []
              }
              selectedOptions={qaViewFilter.agents?.map((a) => a.agent_id) || []}
              onOptionToggle={(agentId) => {
                setQAViewFilter((prev) => {
                  const currentAgents = prev.agents || [];
                  const isSelected = currentAgents.some((a) => a.agent_id === agentId);

                  let newAgents;
                  if (isSelected) {
                    // Remove agent
                    newAgents = currentAgents.filter((a) => a.agent_id !== agentId);
                  } else {
                    // Add agent
                    const agentToAdd = availableAgents?.find((a) => a.agent_id === agentId);
                    if (agentToAdd) {
                      newAgents = [...currentAgents, agentToAdd];
                    } else {
                      newAgents = currentAgents;
                    }
                  }

                  return {
                    ...prev,
                    agents: newAgents.length > 0 ? newAgents : undefined,
                  };
                });
              }}
              allowMultiple={true}
              selectAllOption={true}
              onSelectAllToggle={(checked) => {
                setQAViewFilter((prev) => ({
                  ...prev,
                  agents: checked ? availableAgents : undefined,
                }));
              }}
              openDropdown={openDropdown}
              handleDropdownOpen={handleDropdownOpen}
              handleDropdownClose={handleDropdownClose}
              loading={salesMode ? false : isFiltersLoading}
              showSearch={true}
              onlyOption={!availableAgents?.length && !isFiltersLoading}
            />

            <DatePickerDemo
              dateRange={globalTicketFilter.time_range.lookback}
              handleDateRangeChange={handleDateRangeChange}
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
              }}
              setToDate={(newValue) => {
                if (!newValue) return;
                setGlobalTicketFilter((currentFilters) => ({
                  ...currentFilters,
                  time_range: {
                    lookback: DateRangeValue.CUSTOM,
                    start_time: currentFilters.time_range.start_time,
                    end_time: newValue.getTime(),
                    timezone: currentFilters.time_range.timezone,
                  },
                }));
              }}
            />
          </div>
        </div>

        <div className="flex-1 overflow-hidden">
          <Tabs
            value={currentTab}
            onValueChange={handleTabChange}
            className="w-full h-full flex flex-col"
          >
            <TabsList className="flex w-full bg-transparent relative border-b border-border justify-start rounded-none h-auto p-0">
              <TabsTrigger
                value="overview"
                className="relative px-4 py-3 data-[state=active]:text-primary data-[state=inactive]:text-muted-foreground data-[state=active]:shadow-none data-[state=active]:bg-transparent hover:text-primary transition-colors rounded-none after:content-[''] after:absolute after:bottom-0 after:left-0 after:right-0 after:h-[2px] after:bg-primary data-[state=active]:after:w-full after:w-0 after:transition-all after:duration-300"
              >
                Overview
              </TabsTrigger>

              {drilldownFlag && (
                <TabsTrigger
                  key="drilldown-tab"
                  value="drilldown"
                  className="relative px-4 py-3 data-[state=active]:text-primary data-[state=inactive]:text-muted-foreground data-[state=active]:shadow-none data-[state=active]:bg-transparent hover:text-primary transition-colors rounded-none after:content-[''] after:absolute after:bottom-0 after:left-0 after:right-0 after:h-[2px] after:bg-primary data-[state=active]:after:w-full after:w-0 after:transition-all after:duration-300 after:origin-left after:animate-in after:slide-in-from-left-2 after:duration-300"
                >
                  {getFlagConfig(drilldownFlag)?.label || 'Drilldown'}
                </TabsTrigger>
              )}

              <TabsTrigger
                value="rubrics"
                className="relative px-4 py-3 data-[state=active]:text-primary data-[state=inactive]:text-muted-foreground data-[state=active]:shadow-none data-[state=active]:bg-transparent hover:text-primary transition-colors rounded-none after:content-[''] after:absolute after:bottom-0 after:left-0 after:right-0 after:h-[2px] after:bg-primary data-[state=active]:after:w-full after:w-0 after:transition-all after:duration-300"
              >
                Rubrics
              </TabsTrigger>
            </TabsList>

            <TabsContent
              value="overview"
              className="flex-1 overflow-hidden data-[state=active]:animate-in data-[state=active]:fade-in-0 data-[state=active]:slide-in-from-right-2 data-[state=active]:duration-300"
            >
              <div className="overflow-auto h-full">
                {/* QA Metrics Grid */}
                <div className="mt-4 mb-6 animate-in fade-in slide-in-from-left-2 duration-300">
                  <QAMetricsGrid
                    metricsData={finalMetricsData}
                    isLoading={isLoading}
                    selectedFlags={[]}
                    onFlagClick={handleFlagClick}
                  />
                </div>

                {/* QA Charts */}
                <div className="mb-6">
                  {isLoading ? (
                    <div className="grid grid-cols-12 gap-4">
                      <ChartSkeleton />
                      <ChartSkeleton />
                      <ChartSkeleton />
                    </div>
                  ) : finalChartsData?.charts && finalChartsData.charts.length > 0 ? (
                    <div
                      className="grid grid-cols-12 gap-4"
                      style={{ gridAutoRows: `${ROW_SIZE}px` }}
                    >
                      {finalChartsData.charts.map((chart) => {
                        const { position, type } = chart;
                        const gridStyle = {
                          gridColumn: `span ${position.xSpan}`,
                          gridRow: `span ${position.ySpan}`,
                        };
                        // Calculate height using the same formula as main dashboard
                        const height = getChartHeight({
                          h: position.ySpan,
                        });

                        // Render line charts
                        if (type === 'line') {
                          return (
                            <div key={chart.id} style={gridStyle}>
                              <DashboardLineChart
                                chart={chart.data}
                                title={chart.title}
                                isShowLegend={chart.is_show_legend}
                                height={height}
                                autoScaleYAxis={true}
                              />
                            </div>
                          );
                        }
                        return null;
                      })}
                    </div>
                  ) : (
                    <div className="text-center py-12">
                      <p className="text-slate-400">No charts available</p>
                    </div>
                  )}
                </div>
              </div>
            </TabsContent>

            <TabsContent
              value="drilldown"
              className="flex-1 overflow-hidden data-[state=active]:animate-in data-[state=active]:fade-in-0 data-[state=active]:duration-200"
            >
              {drilldownFlag && (
                <div className="h-full mt-4 animate-in fade-in slide-in-from-right-2 duration-300">
                  <QAMetricDrilldown
                    flagType={drilldownFlag}
                    chartData={(() => {
                      const chartTitle = QA_FLAG_TO_CHART_TITLE[drilldownFlag];
                      const foundChart = finalChartsData?.charts?.find(
                        (c) => c.title === chartTitle && c.type === 'line',
                      );
                      if (!foundChart && finalChartsData?.charts) {
                        console.warn(
                          `[QA View] Chart not found for flag: ${drilldownFlag}`,
                          `Expected title: "${chartTitle}"`,
                          `Available charts: ${finalChartsData.charts.map((c) => c.title).join(', ')}`,
                        );
                      }
                      // Filter ensures only line charts with MultiLineChartData structure
                      return foundChart as any;
                    })()}
                  />
                </div>
              )}
            </TabsContent>

            <TabsContent
              value="rubrics"
              className="flex-1 overflow-hidden data-[state=active]:animate-in data-[state=active]:fade-in-0 data-[state=active]:duration-200"
            >
              <QARubricsTab />
            </TabsContent>
          </Tabs>
        </div>
      </div>
    </PageContainer>
  );
};

export default withProtectedRoute(QAViewPage, AuthRole.MEMBER);
