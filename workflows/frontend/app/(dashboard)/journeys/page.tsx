'use client';

import React, { useCallback, useEffect, useMemo, useState } from 'react';
import { useJourneys, useJourneyTickets } from './page.state';
import PageContainer from '@/components/containers/PageContainer';
import AnimatedEmptyState from '@/components/cards/emptyCards/animatedEmptyCards';
import { voiceTicketTableOrder } from '@/lists/tables/voice_ticket_table_order';
import { emailTicketTableOrder } from '@/lists/tables/email_ticket_table_order';
import { chatTicketTableOrder } from '@/lists/tables/chat_ticket_table_order';
import { stringToSentenceCase } from '@/lib/strings/stringToSentenceCase';
import { useAtom, useAtomValue, useSetAtom } from 'jotai';
import { DEFAULT_JOURNEYS_TABLE_PAGINATION } from './constants';
import { filterTicketsByRole } from '../tickets/utils/ticketFiltering';
import { useAuthInfo } from '@propelauth/react';
import { activeOrgAtom } from '@/jotai/auth';
import {
  journeysTicketFilterAtom,
  selectedJourneysTableTicketIndexAtom,
  selectedJourneysTableTicketAtom,
  currentJourneyResultIndexAtom,
  selectedJourneyIdSyncAtom,
  selectedJourneyStepsSyncAtom,
} from '@/jotai/journeys';
import { useJourneysTickets } from './hooks/useJourneysTickets';
import FilterDropdown from '@/components/ui/FilterDropdown';
import { orgConfigsAtom } from '@/jotai/auth';
import { globalTicketFilterAtom } from '@/jotai/dashboard';
import { TicketMedium } from './types';
import { useTicketNavigation } from '../tickets/components/tickets-table/components/ticket-sheet/hooks';
import InsightsEmptyDisplayCards from '@/components/cards/emptyCards/animatedEmptyCards/insightsEmptyDisplayCards';
import { JourneysFilterPanel } from './components/JourneysFilterPanel';
import { DatePickerDemo, DateRangeValue } from '@/components/ui/date-range-picker';
import { dateRangeLookbackList } from '@/lists/pickers/dateRangeLookbackList';
import { DATE_RANGE_VALUE_TO_FILTER } from '@/app/(dashboard)/dashboard/constants';
import { useTimezone } from '@/hooks/use-timezone';
import { JourneysSkeleton } from './components/JourneysSkeleton';
import { DynamicTable } from '@/components/tables/DynamicTable';
import { SearchX } from 'lucide-react';
import { TicketSheet } from '../tickets/components/tickets-table/components/ticket-sheet';
import { Heading6 } from '@/components/typography/brand';
import { TicketCell } from '../tickets/components/tickets-table/components/ticket-cell';
import { NetworkGraph } from './components/NetworkGraph';
import { SearchBar } from '../tickets/components/SearchBar';
import { JourneysTicketTableFilter } from './types';
import { debounce } from 'lodash-es';
import { OrderedJourneyStepsDropdown } from './components/OrderedJourneyStepsDropdown';
import { ChartOptimizationPanel } from './components/ChartOptimizationPanel';
import PageHeader from '@/components/typography/PageHeader';
import { ProgressBar } from '@/components/loaders/ProgressBar';

const Journeys = () => {
  const [globalTicketFilter, setGlobalTicketFilter] = useAtom(globalTicketFilterAtom);
  const [journeysTicketTableFilter, setJourneysTicketTableFilter] =
    useAtom(journeysTicketFilterAtom);
  const [currentJourneyResultIndex, setCurrentJourneyResultIndex] = useAtom(
    currentJourneyResultIndexAtom,
  );
  const [selectedJourneySteps, setSelectedJourneySteps] = useAtom(selectedJourneyStepsSyncAtom);
  const [currentPage, setCurrentPage] = useState(1);
  const [searchKeywords, setSearchKeywords] = useState('');
  const [volumeThreshold, setVolumeThreshold] = useState<number>(0);
  const [topNPerLevel, setTopNPerLevel] = useState<number>(100);
  const timezone = useTimezone();

  const { isLoading: isJourneysLoading, isFetching: isJourneysFetching, data } = useJourneys();

  const [selectedJourneyId, setSelectedJourneyId] = useAtom(selectedJourneyIdSyncAtom);
  useEffect(() => {
    if (data?.journeys && data.journeys.length > 0) {
      if (!selectedJourneyId || !data.journeys.some((j: any) => j.id === selectedJourneyId)) {
        setSelectedJourneyId(data.journeys[0].id);
      }
    }
  }, [data?.journeys, selectedJourneyId, setSelectedJourneyId]);

  // Debounced search function
  const debouncedSearch = useCallback(
    debounce((value: string) => {
      setJourneysTicketTableFilter((prev) => ({
        ...prev,
        keywords: value,
        page: 1,
      }));
    }, 500),
    [setJourneysTicketTableFilter],
  );

  // Handle search with debouncing
  const handleSearch = useCallback(
    (value: string) => {
      setSearchKeywords(value);
      if (!value.trim()) {
        // Clear search immediately
        setJourneysTicketTableFilter((prev) => ({
          ...prev,
          keywords: '',
          page: 1,
        }));
      } else {
        // Use debounced search for non-empty values
        debouncedSearch(value);
      }
    },
    [debouncedSearch, setJourneysTicketTableFilter],
  );

  // Clean up debounce on unmount
  useEffect(() => {
    return () => {
      debouncedSearch.cancel();
    };
  }, [debouncedSearch]);

  // Sync search keywords with filter state
  useEffect(() => {
    setSearchKeywords(journeysTicketTableFilter.keywords || '');
  }, [journeysTicketTableFilter.keywords]);

  // ------------------------------------------------------------------
  // Sync selectedJourneyId and journey steps to the table filter so backend receives it
  // ------------------------------------------------------------------
  useEffect(() => {
    setJourneysTicketTableFilter((prev: any) => ({
      ...prev,
      journey_id: selectedJourneyId,
      journey_steps: selectedJourneySteps,
    }));
  }, [selectedJourneyId, selectedJourneySteps, setJourneysTicketTableFilter]);

  // Extract the data from the response structure
  const journeys = data?.journeys || [];
  const selectedJourneyData = data?.selectedJourney;

  // Get the current journey data
  const currentJourney = selectedJourneyData || journeys[currentJourneyResultIndex];
  const ticketIds = currentJourney?.ticket_ids || [];
  const ticketMedium = globalTicketFilter.ticket_medium;

  // Use the hook to fetch tickets for the current journey
  const {
    data: ticketsData,
    isLoading: isTicketsLoading,
    isFetching: isTicketsFetching,
  } = useJourneyTickets(
    currentJourney?.org_id,
    ticketMedium,
    ticketIds,
    journeysTicketTableFilter.page,
  );

  const originalTickets = ticketsData?.tickets || [];
  const pagination = ticketsData?.pagination || DEFAULT_JOURNEYS_TABLE_PAGINATION;

  // Get auth info for role-based filtering
  const { userClass } = useAuthInfo();
  const activeOrg = useAtomValue(activeOrgAtom);

  // Apply role-based filtering to tickets
  const tickets = useMemo(() => {
    return filterTicketsByRole(originalTickets, userClass, activeOrg);
  }, [originalTickets, userClass, activeOrg]);

  // Sync currentPage with the filter
  useEffect(() => {
    if (currentPage !== journeysTicketTableFilter.page) {
      setCurrentPage(journeysTicketTableFilter.page);
    }
  }, [journeysTicketTableFilter.page, currentPage]);

  const {
    isSheetOpen,
    openDropdown,
    handleDropdownClose,
    handleDropdownOpen,
    setIsSheetOpen,
    handleRowClick,
    handleSortColumn,
  } = useJourneysTickets();

  const [journeyTicketIndex, setJourneyTicketIndex] = useAtom(selectedJourneysTableTicketIndexAtom);
  const setSelectedJourneyTicket = useSetAtom(selectedJourneysTableTicketAtom);
  const orgConfigs = useAtomValue(orgConfigsAtom);
  const availableTicketMediums = orgConfigs?.ticket_mediums || [];

  // Update selected ticket when index changes
  useEffect(() => {
    if (journeyTicketIndex !== null && tickets.length > 0 && journeyTicketIndex < tickets.length) {
      setSelectedJourneyTicket(tickets[journeyTicketIndex]);
    }
  }, [journeyTicketIndex, tickets, setSelectedJourneyTicket]);

  // Create a function to order the table columns based on ticket type
  const orderTableColumns = useCallback(() => {
    if (!tickets.length) return [];

    // Generic function to handle all ticket types
    const orderTicket = (ticket: any, orderKeys: string[]) => {
      const orderedTicket: Record<string, any> = {};
      orderKeys.forEach((key) => {
        if (key.includes('.')) {
          // Handle nested properties
          const [parent, child] = key.split('.');
          if (
            parent in ticket &&
            ticket[parent] &&
            typeof ticket[parent] === 'object' &&
            child in ticket[parent]
          ) {
            orderedTicket[key] = ticket[parent][child];
          } else {
            orderedTicket[key] = undefined; // Handle missing nested properties
          }
        } else if (key in ticket) {
          // Handle regular properties
          orderedTicket[key] = ticket[key];
        }
      });
      return orderedTicket;
    };

    const firstTicket = tickets[0];

    // Check ticket type and apply appropriate ordering
    if ('call_id' in firstTicket) {
      // Voice ticket order
      return tickets.map((ticket: any) => orderTicket(ticket, voiceTicketTableOrder));
    } else if ('subject' in firstTicket) {
      // Email ticket order
      return tickets.map((ticket: any) => orderTicket(ticket, emailTicketTableOrder));
    } else {
      // Chat ticket order
      return tickets.map((ticket: any) => orderTicket(ticket, chatTicketTableOrder));
    }
  }, [tickets]);

  // Replace the original table with the ordered one
  const table = orderTableColumns();

  // Update the handleRowClick function to also set the ticket index
  const handleTicketClick = (ticket: any, index: number) => {
    handleRowClick(ticket);
    setJourneyTicketIndex(index);
  };

  // Define columns for the DynamicTable
  const columns = useMemo(() => {
    if (!table.length) return [];

    return Object.keys(table[0]).map((key) => {
      const withoutPeriodPrefix = key.includes('.') ? key.substring(key.indexOf('.') + 1) : key;

      return {
        key,
        header: stringToSentenceCase(withoutPeriodPrefix),
      };
    });
  }, [table]);

  const defaultHeader = () => {
    return (
      <>
        <div className="flex items-center mb-4">
          <PageHeader title={'Journeys'} />
        </div>
        <div className="flex items-center mb-4 h-8">
          <div className="flex gap-2 mr-2">
            <div className="min-w-[300px] max-w-[300px]">
              <SearchBar
                value={searchKeywords}
                onChange={handleSearch}
                onSearch={() => {
                  // Trigger search immediately on Enter
                  setJourneysTicketTableFilter((prev) => ({
                    ...prev,
                    keyword: searchKeywords,
                    page: 1,
                  }));
                }}
                placeholder="Search journeys..."
              />
            </div>
          </div>
          <div
            className="flex-1 overflow-x-auto"
            style={{ scrollbarWidth: 'none', msOverflowStyle: 'none' }}
          >
            <div className="flex items-center space-x-2 min-w-max justify-end pr-2">
              {/* Journey selector */}
              {journeys && journeys.length > 1 && (
                <FilterDropdown
                  triggerClassName="w-auto"
                  label="Journey"
                  options={journeys.map((journey: any) => ({
                    label: journey.name,
                    value: journey.id,
                  }))}
                  selectedOptions={selectedJourneyId ? [selectedJourneyId] : []}
                  onOptionToggle={(journeyId) => {
                    setSelectedJourneyId(journeyId);
                  }}
                  allowMultiple={false}
                  selectAllOption={false}
                  openDropdown={openDropdown}
                  handleDropdownOpen={handleDropdownOpen}
                  handleDropdownClose={handleDropdownClose}
                  loading={isJourneysLoading}
                  showSelectedValue={true}
                  showSearch={false}
                  onlyOption={journeys.length === 1}
                />
              )}
              {/* {availableTicketMediums?.length > 1 && (
                                <FilterDropdown
                                    label="Medium"
                                    options={availableTicketMediums}
                                    selectedOptions={[globalTicketFilter?.ticket_medium || ""]}
                                    onOptionToggle={(ticketMedium) => {
                                        // Only update the global filter if the medium is different
                                        if (globalTicketFilter.ticket_medium !== ticketMedium) {
                                            setGlobalTicketFilter((prevState) => ({
                                                ...prevState,
                                                ticket_medium: ticketMedium as TicketMedium,
                                            }));
                                        }
                                    }}
                                    allowMultiple={false}
                                    selectAllOption={false}
                                    openDropdown={openDropdown}
                                    handleDropdownOpen={handleDropdownOpen}
                                    handleDropdownClose={handleDropdownClose}
                                    loading={isJourneysLoading}
                                    showSelectedValue={true}
                                    showSearch={false}
                                    onlyOption={availableTicketMediums?.length === 1}
                                />
                            )} */}
              <DatePickerDemo
                dateRange={globalTicketFilter.time_range.lookback}
                handleDateRangeChange={(value) => {
                  if (value === 'none') return;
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
                }}
                allowedDateRanges={dateRangeLookbackList as DateRangeValue[]}
                showSearch={false}
                isLoading={isJourneysLoading}
              />
              {/* Journey Steps selector */}
              <OrderedJourneyStepsDropdown
                selectedSteps={selectedJourneySteps}
                onStepsChange={setSelectedJourneySteps}
                openDropdown={openDropdown}
                handleDropdownOpen={handleDropdownOpen}
                handleDropdownClose={handleDropdownClose}
                loading={isJourneysLoading}
              />
              {/* Chart Optimization Panel */}
              <ChartOptimizationPanel
                volumeThreshold={volumeThreshold}
                topNPerLevel={topNPerLevel}
                onVolumeThresholdChange={setVolumeThreshold}
                onTopNPerLevelChange={setTopNPerLevel}
              />
              {/* Filter Panel - moved to header */}
              <JourneysFilterPanel />
            </div>
          </div>
        </div>
      </>
    );
  };

  // Render the header section with filters and search
  const renderHeaderSection = () => {
    return <div className="w-full">{defaultHeader()}</div>;
  };

  // Add this function for the empty state
  function NoJourneysState() {
    return (
      <AnimatedEmptyState
        displayCards={<InsightsEmptyDisplayCards />}
        title="No journeys found"
        description="Try updating the selected report period or ticket medium"
      />
    );
  }

  const hasData = currentJourney && tickets.length > 0;
  const isLoading = isJourneysLoading || isTicketsLoading;
  const isFetching = isJourneysFetching || isTicketsFetching;

  // Initialize keyboard navigation
  useTicketNavigation({
    pagination: {
      currentPage: pagination.page,
      totalPages: pagination.total_pages || 1,
      onPageChange: (page) => {
        setJourneysTicketTableFilter((prev) => ({
          ...prev,
          page,
        }));
      },
      rowsPerPage: pagination.items_per_page || 50,
    },
    ticketIndexAtom: selectedJourneysTableTicketIndexAtom,
    selectedTicketAtom: selectedJourneysTableTicketAtom,
    tickets,
  });

  return (
    <div className="h-full overflow-y-auto">
      <PageContainer>
        {renderHeaderSection()}
        {(isTicketsLoading || isTicketsFetching) && (
          <div className="mt-2">
            <ProgressBar className="w-full" color="bg-primary" duration={4000} />
          </div>
        )}

        <div className="flex flex-col journeys-scroll-container">
          <NetworkGraph
            data={currentJourney?.sankey_data}
            isLoading={isJourneysLoading}
            isFetching={isJourneysFetching}
            height={600}
            journeySteps={journeysTicketTableFilter.journey_steps}
            volumeThreshold={volumeThreshold}
            topNPerLevel={topNPerLevel}
            currentFilters={{
              intents: journeysTicketTableFilter.intents,
              sub_intents: journeysTicketTableFilter.sub_intents,
              call_mediums: journeysTicketTableFilter.call_mediums,
              tags: journeysTicketTableFilter.tags,
              reasons: journeysTicketTableFilter.reasons,
              resolution_statuses: journeysTicketTableFilter.resolution_statuses,
              statuses: journeysTicketTableFilter.statuses,
              sentiments: journeysTicketTableFilter.sentiments,
            }}
            onNodeClick={({ field, value }) => {
              setJourneysTicketTableFilter((prev) => {
                // Map journey step names to filter field names
                const fieldMapping: Record<string, keyof JourneysTicketTableFilter> = {
                  intent: 'intents',
                  sub_intents: 'sub_intents', // Map sub_intents to sub_intents filter
                  call_medium: 'call_mediums',
                  tag: 'tags',
                  reason: 'reasons',
                  resolution_status: 'resolution_statuses',
                  status: 'statuses',
                  sentiment: 'sentiments',
                };

                const filterField = fieldMapping[field];
                if (!filterField) {
                  console.warn(`Unknown field: ${field}`);
                  return prev;
                }

                // Ensure the field array exists
                const updated: any = { ...prev, page: 1 };
                if (!updated[filterField] || !Array.isArray(updated[filterField])) {
                  updated[filterField] = [];
                }

                // Check if the value is already in the filter (active filter)
                const isActiveFilter = updated[filterField].includes(value);

                if (isActiveFilter) {
                  // Remove the filter if it's already active
                  updated[filterField] = updated[filterField].filter(
                    (item: string) => item !== value,
                  );
                } else {
                  // Add the filter if it's not active
                  updated[filterField] = [...updated[filterField], value];
                }

                return updated;
              });
            }}
          />

          {isLoading || isFetching ? (
            <JourneysSkeleton />
          ) : hasData || isLoading || isFetching ? (
            <>
              <DynamicTable
                data={table}
                columns={columns}
                headerMapping={{
                  created_at: 'Created',
                  duration_seconds: 'Duration',
                  from_number: 'From',
                  to_number: 'To',
                  agent_name: 'Agent',
                }}
                copyableColumns={['agent_name', 'from_number', 'conversation_id']}
                primaryColumns={['agent_name', 'from_number', 'status', 'ticket_type', 'subject']}
                containerClassName="h-[720px]"
                CellComponent={TicketCell}
                isLoading={isLoading}
                isFetching={isFetching}
                onRowClick={(row, index) => handleTicketClick(tickets[index], index)}
                headerSection={<Heading6 className="mt-4 mb-2">Associated tickets</Heading6>}
                pagination={
                  pagination.total_pages > 1
                    ? {
                        currentPage: pagination.page,
                        totalPages: pagination.total_pages || 1,
                        rowsPerPage: pagination.items_per_page || 50,
                        onPageChange: (page) => {
                          setJourneysTicketTableFilter((prev) => ({
                            ...prev,
                            page,
                          }));
                        },
                        onRowsPerPageChange: (rowsPerPage) => {
                          setJourneysTicketTableFilter((prev) => ({
                            ...prev,
                            items_per_page: rowsPerPage,
                            page: 1, // Reset to first page when changing rows per page
                          }));
                        },
                        totalFiltered: pagination.total,
                        totalUnfiltered: pagination.total_unfiltered,
                        entitySingular: 'ticket',
                        entityPlural: 'tickets',
                      }
                    : null
                }
                emptyState={{
                  header: 'No tickets found',
                  description: 'There are no tickets related to this journey',
                  icon: SearchX,
                }}
                sortField={journeysTicketTableFilter.sort_by}
                sortDirection={journeysTicketTableFilter.sort_order}
                onSort={handleSortColumn}
              />
              <TicketSheet
                isOpen={isSheetOpen}
                onClose={() => {
                  setJourneyTicketIndex(null);
                  setIsSheetOpen(false);
                }}
                pagination={{
                  currentPage: pagination.page,
                  totalPages: pagination.total_pages || 1,
                  onPageChange: (page) => {
                    setJourneysTicketTableFilter((prev) => ({
                      ...prev,
                      page,
                    }));
                  },
                  rowsPerPage: pagination.items_per_page || 10,
                }}
                ticketIndexAtom={selectedJourneysTableTicketIndexAtom}
                ticketAtom={selectedJourneysTableTicketAtom}
                tickets={tickets}
                enableKeyboardNavigation={false}
              />
            </>
          ) : (
            <div className="flex flex-col overflow-hidden" style={{ height: 'calc(100vh - 32px)' }}>
              <div className="flex-1 flex min-h-screen items-center justify-center">
                <NoJourneysState />
              </div>
            </div>
          )}
        </div>
      </PageContainer>
    </div>
  );
};

export default Journeys;
