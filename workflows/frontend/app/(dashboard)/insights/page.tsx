'use client';

import React, { useCallback, useEffect, useMemo, useState } from 'react';
import { useInsights, useOrgInsights } from './page.state';
import PageContainer from '@/components/containers/PageContainer';
import AnimatedEmptyState from '@/components/cards/emptyCards/animatedEmptyCards';
import { useAtom, useAtomValue } from 'jotai';
import { insightsTicketFilterAtom, selectedInsightIdSyncAtom } from '@/jotai/insights';
import FilterDropdown from '@/components/ui/FilterDropdown';
import { orgConfigsAtom } from '@/jotai/auth';
import { globalTicketFilterAtom } from '@/jotai/dashboard';
import { TicketMedium } from './types';
import { CreateInsightRunButton } from './components/CreateInsightRunButton';
import InsightsEmptyDisplayCards from '@/components/cards/emptyCards/animatedEmptyCards/insightsEmptyDisplayCards';
import InsightItemsBreakoutChart from './components/InsightItemsBreakoutChart';
import { InsightsSkeleton } from './components/InsightsSkeleton';
import { BaseBreadcrumb } from '@/app/(dashboard)/knowledge/shared/base-breadcrumb';
import { formatDate } from '@/lib/formatters/formatDate';
import InsightActionsDropdown from './components/InsightActionsDropdown';
import { InsightFormModal } from './components/InsightFormModal';
import { salesModeAtom } from '@/jotai/dashboard';
import { useSalesTargetsInsights } from './hooks/useSalesTargetsInsights';

const Insights = () => {
  const [globalTicketFilter, setGlobalTicketFilter] = useAtom(globalTicketFilterAtom);
  const [insightsTicketTableFilter, setInsightsTicketTableFilter] =
    useAtom(insightsTicketFilterAtom);
  const [isCreateModalOpen, setIsCreateModalOpen] = useState(false);
  const [isEditModalOpen, setIsEditModalOpen] = useState(false);
  const [openDropdown, setOpenDropdown] = useState<string | null>(null);

  const salesMode = useAtomValue(salesModeAtom);

  const {
    isLoading: isInsightsLoading,
    isFetching: isInsightsFetching,
    data: insightsData,
    refetch,
  } = useInsights();

  const {
    data: orgInsightsData,
    isLoading: isOrgInsightsLoading,
    refetch: refetchOrgInsights,
  } = useOrgInsights();

  // Use sales targets hook to override data when sales mode is enabled
  const salesTargetsData = useSalesTargetsInsights(salesMode, insightsData);
  const data = salesTargetsData.data;
  const orgInsights = salesMode ? salesTargetsData.orgInsights || [] : orgInsightsData;

  // Simple refresh function that refreshes both queries
  const refreshInsightsData = useCallback(() => {
    refetch();
    refetchOrgInsights();
  }, [refetch, refetchOrgInsights]);

  // ------------------------------------------------------------------
  // Selected Insight ID – persisted via atom <-> localStorage sync
  // ------------------------------------------------------------------

  const [selectedInsightId, setSelectedInsightId] = useAtom(selectedInsightIdSyncAtom);

  // Derived selected insight object for edit button
  const selectedInsight = useMemo(() => {
    return orgInsights?.find((i) => i.id === selectedInsightId);
  }, [orgInsights, selectedInsightId]);

  // If the stored ID is no longer present in the fetched list, default to first
  useEffect(() => {
    if (orgInsights && orgInsights.length > 0) {
      if (!selectedInsightId || !orgInsights.some((i) => i.id === selectedInsightId)) {
        setSelectedInsightId(orgInsights[0].id);
      }
    }
  }, [orgInsights, selectedInsightId, setSelectedInsightId]);

  // ------------------------------------------------------------------
  // Sync selectedInsightId to the table filter so backend receives it
  // ------------------------------------------------------------------
  useEffect(() => {
    if (selectedInsightId) {
      setInsightsTicketTableFilter((prev) => ({
        ...prev,
        insight_id: selectedInsightId,
        // Reset run_id when switching insights to ensure first run loads
        run_id: undefined,
      }));
    }
  }, [selectedInsightId, setInsightsTicketTableFilter]);

  // Extract the data from the new response structure
  const runs = data?.runs || [];
  const selectedRun = data?.selectedRun;

  const orgConfigs = useAtomValue(orgConfigsAtom);
  const availableTicketMediums = orgConfigs?.ticket_mediums || [];

  const handleDropdownOpen = useCallback((id: string) => setOpenDropdown(id), []);
  const handleDropdownClose = useCallback(() => setOpenDropdown(null), []);

  return (
    <div className="h-full overflow-y-auto">
      <PageContainer>
        {/* Bigger Header with wrench button and generate insights button */}
        <div className="flex items-center justify-between mb-4">
          <div className="flex items-center">
            <BaseBreadcrumb items={[]} title="Insights" />
          </div>
        </div>

        {/* Filters row - hidden in sales mode */}
        {!salesMode && (
          <div className="flex items-center mb-4 h-8">
            <div className="flex gap-2 mr-2">
              {/* Always render dropdown, even while loading, to prevent delay */}
              {(orgInsights && orgInsights.length > 0) || isOrgInsightsLoading ? (
                <FilterDropdown
                  label="Insight"
                  options={(orgInsights || []).map((insight) => ({
                    label: insight.name,
                    value: insight.id,
                  }))}
                  selectedOptions={selectedInsightId ? [selectedInsightId] : []}
                  onOptionToggle={(insightId) => {
                    setSelectedInsightId(insightId);
                  }}
                  allowMultiple={false}
                  selectAllOption={false}
                  openDropdown={openDropdown}
                  handleDropdownOpen={handleDropdownOpen}
                  handleDropdownClose={handleDropdownClose}
                  loading={isOrgInsightsLoading}
                  showSelectedValue={true}
                  showSearch={false}
                  onlyOption={(orgInsights?.length || 0) === 1}
                  expandContentWidth={true}
                  disableTruncation={true}
                />
              ) : null}
            </div>
            <div
              className="flex-1 overflow-x-auto"
              style={{ scrollbarWidth: 'none', msOverflowStyle: 'none' }}
            >
              <div className="flex items-center space-x-2 min-w-max justify-end pr-2">
                {availableTicketMediums?.length > 1 && (
                  <FilterDropdown
                    label="Medium"
                    options={availableTicketMediums}
                    selectedOptions={[globalTicketFilter?.ticket_medium || '']}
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
                    loading={isInsightsLoading}
                    showSelectedValue={true}
                    showSearch={false}
                    onlyOption={availableTicketMediums?.length === 1}
                    expandContentWidth={true}
                  />
                )}
                {/* Insight selector – UI only for now */}
                {selectedRun && (
                  <FilterDropdown
                    triggerClassName="w-auto"
                    label="Run"
                    options={runs.map((run) => ({
                      label: `${formatDate(run.created_at)}`,
                      value: run.id,
                    }))}
                    selectedOptions={[selectedRun.id]}
                    onOptionToggle={(runId) => {
                      setInsightsTicketTableFilter({
                        ...insightsTicketTableFilter,
                        run_id: runId,
                      });
                    }}
                    allowMultiple={false}
                    selectAllOption={false}
                    openDropdown={openDropdown}
                    handleDropdownOpen={handleDropdownOpen}
                    handleDropdownClose={handleDropdownClose}
                    loading={isInsightsLoading}
                    showSelectedValue={true}
                    showSearch={false}
                    onlyOption={runs.length === 1}
                    expandContentWidth={true}
                    disableTruncation={true}
                  />
                )}
                <CreateInsightRunButton
                  onSuccess={refreshInsightsData}
                  ticketMedium={globalTicketFilter.ticket_medium}
                />
                <InsightActionsDropdown
                  onEdit={() => {
                    if (selectedInsight) {
                      setIsEditModalOpen(true);
                    }
                  }}
                  onCreate={() => {
                    setIsCreateModalOpen(true);
                  }}
                  isVisible={true}
                  isEditMode={!!selectedInsight}
                  openDropdown={openDropdown}
                  handleDropdownOpen={handleDropdownOpen}
                  handleDropdownClose={handleDropdownClose}
                />
              </div>
            </div>
          </div>
        )}

        {/* Main Content */}
        <div className="flex flex-col">
          {isInsightsLoading || isInsightsFetching ? (
            <InsightsSkeleton />
          ) : selectedRun && selectedRun.items?.length > 0 ? (
            <InsightItemsBreakoutChart
              header={selectedInsight?.name || ''}
              InsightRun={selectedRun}
            />
          ) : (
            <div className="flex flex-col overflow-hidden" style={{ height: 'calc(100vh - 32px)' }}>
              <div className="flex-1 flex min-h-screen items-center justify-center">
                <AnimatedEmptyState
                  displayCards={<InsightsEmptyDisplayCards />}
                  title="No insights found"
                  description="Try updating the selected report period or ticket medium"
                />
              </div>
            </div>
          )}
        </div>
      </PageContainer>

      {/* Create Insight Modal */}
      <InsightFormModal
        mode="create"
        open={isCreateModalOpen}
        onOpenChange={setIsCreateModalOpen}
        onSuccess={refreshInsightsData}
      />

      {/* Edit Insight Modal */}
      {selectedInsight && (
        <InsightFormModal
          mode="edit"
          open={isEditModalOpen}
          onOpenChange={setIsEditModalOpen}
          onSuccess={refreshInsightsData}
          defaultValues={selectedInsight}
          insightId={selectedInsight.id}
        />
      )}
    </div>
  );
};

export default Insights;
