import React, { useState, useMemo, useEffect, useCallback } from 'react';
import { InsightRun } from '../types';
import { VoiceTicket, ChatTicket, EmailTicket } from '../../tickets/types';
import { WaterfallChartRecharts as WaterfallChart } from '@/components/charts/charts/WaterfallChartRecharts';
import { InsightDetailCard } from './InsightDetailCard';
import { useInsightTickets } from '../page.state';
import { useAtom, useAtomValue, useSetAtom } from 'jotai';
import { globalTicketFilterAtom } from '@/jotai/dashboard';
import {
  insightsTicketFilterAtom,
  selectedInsightsTableTicketIndexAtom,
  selectedInsightsTableTicketAtom,
} from '@/jotai/insights';
import { DEFAULT_INSIGHTS_TABLE_PAGINATION } from '../constants';
import { filterTicketsByRole } from '../../tickets/utils/ticketFiltering';
import { useAuthInfo } from '@propelauth/react';
import { activeOrgAtom } from '@/jotai/auth';
import { salesModeAtom } from '@/jotai/dashboard';
import { TicketSheet } from '../../tickets/components/tickets-table/components/ticket-sheet';
import { useInsightsTickets } from '../hooks/useInsightsTickets';
import { TrendingUp, Target, FileSearch, Sparkles } from 'lucide-react';
import { formatNumber } from '@/app/utils/numbers/formatNumber';

interface InsightItemsBreakoutChartProps {
  header: string;
  InsightRun: InsightRun;
}

interface SalesMetric {
  label: string;
  value: string;
  subLabel?: string;
  icon: React.ReactNode;
  color: string;
}

const SalesMetricsCards: React.FC<{
  ticketStatistics: InsightRun['ticket_statistics'];
  totalImprovement: number;
  insightCount: number;
}> = ({ ticketStatistics, totalImprovement, insightCount }) => {
  const currentRate = ticketStatistics?.percentage_with_signal ?? 0;
  const potentialRate = currentRate + totalImprovement;
  const totalExamined = ticketStatistics?.total_examined ?? 0;

  const metrics: SalesMetric[] = [
    {
      label: 'Current Resolution Rate',
      value: `${currentRate.toFixed(1)}%`,
      subLabel: 'Baseline performance',
      icon: <Target className="h-5 w-5" />,
      color: 'text-blue-400',
    },
    {
      label: 'Potential Resolution Rate',
      value: `${potentialRate.toFixed(1)}%`,
      subLabel: `+${totalImprovement.toFixed(1)}% improvement`,
      icon: <TrendingUp className="h-5 w-5" />,
      color: 'text-emerald-400',
    },
    {
      label: 'Conversations Analyzed',
      value: formatNumber(totalExamined),
      subLabel: 'Last 30 days',
      icon: <FileSearch className="h-5 w-5" />,
      color: 'text-purple-400',
    },
    {
      label: 'Actionable Insights',
      value: String(insightCount),
      subLabel: 'Ready to implement',
      icon: <Sparkles className="h-5 w-5" />,
      color: 'text-amber-400',
    },
  ];

  return (
    <div className="grid grid-cols-2 lg:grid-cols-4 gap-4 mb-8">
      {metrics.map((metric, index) => (
        <div
          key={index}
          className="flex flex-col justify-between px-6 py-5 bg-gradient-to-t from-neutral-400/10 dark:from-slate-500/10 to-transparent backdrop-blur-xl rounded-xl shadow-lg border border-border/30 hover:border-border/50 transition-all duration-200"
        >
          <div className="flex items-start justify-between">
            <p className="text-sm font-medium text-secondary">{metric.label}</p>
            <div className={metric.color}>{metric.icon}</div>
          </div>
          <div className="mt-4">
            <p className="text-3xl font-bold text-primary tracking-tight">{metric.value}</p>
            {metric.subLabel && (
              <p className="text-xs font-medium text-secondary mt-1">{metric.subLabel}</p>
            )}
          </div>
        </div>
      ))}
    </div>
  );
};

const InsightItemsBreakoutChart: React.FC<InsightItemsBreakoutChartProps> = ({
  header,
  InsightRun,
}) => {
  const data = InsightRun.items;
  const [selectedIndex, setSelectedIndex] = useState<number | null>(null);
  const [isSheetOpen, setIsSheetOpen] = useState(false);
  const chartContainerRef = React.useRef<HTMLDivElement>(null);
  const detailCardRef = React.useRef<HTMLDivElement>(null);

  const salesMode = useAtomValue(salesModeAtom);
  const [globalTicketFilter] = useAtom(globalTicketFilterAtom);
  const insightsTicketTableFilter = useAtomValue(insightsTicketFilterAtom);
  const [insightTicketIndex, setInsightTicketIndex] = useAtom(selectedInsightsTableTicketIndexAtom);
  const setSelectedInsightTicket = useSetAtom(selectedInsightsTableTicketAtom);

  const { userClass } = useAuthInfo();
  const activeOrg = useAtomValue(activeOrgAtom);

  const insightItems = useMemo(() => {
    if (!data) return [];
    return [...data]
      .filter((item) => (item.expected_improvement ?? 0) > 0)
      .sort((a, b) => (b.expected_improvement ?? 0) - (a.expected_improvement ?? 0));
  }, [data]);

  const totalImprovement = useMemo(() => {
    return insightItems.reduce((sum, item) => sum + (item.expected_improvement ?? 0), 0);
  }, [insightItems]);

  const currentImprovement = selectedIndex !== null ? insightItems[selectedIndex] : null;
  const ticketIds = currentImprovement?.ticket_ids || [];
  const ticketMedium = globalTicketFilter.ticket_medium;

  const {
    data: ticketsData,
    isLoading: isTicketsLoading,
    isFetching: isTicketsFetching,
  } = useInsightTickets({
    customer_org_id: currentImprovement?.org_id || '',
    ticketMedium: ticketMedium,
    ticketIds: ticketIds,
    page: insightsTicketTableFilter.page,
    salesMode: salesMode,
    sortBy: insightsTicketTableFilter.sort_by,
    sortOrder: insightsTicketTableFilter.sort_order,
    itemsPerPage: insightsTicketTableFilter.items_per_page,
  });

  const originalTickets = ticketsData?.tickets || [];
  const pagination = ticketsData?.pagination || DEFAULT_INSIGHTS_TABLE_PAGINATION;

  const tickets = useMemo(() => {
    return filterTicketsByRole(originalTickets, userClass, activeOrg);
  }, [originalTickets, userClass, activeOrg]);

  useEffect(() => {
    if (insightTicketIndex !== null && tickets.length > 0 && insightTicketIndex < tickets.length) {
      setSelectedInsightTicket(tickets[insightTicketIndex]);
    }
  }, [insightTicketIndex, tickets, setSelectedInsightTicket]);

  const { handleSortColumn, handleRowsPerPageChange, handlePageChange } = useInsightsTickets();

  const handleItemClick = useCallback(
    (name: string) => {
      const index = insightItems.findIndex((item) => item.title === name);
      if (index !== -1) {
        setSelectedIndex(index);
        handlePageChange(1);
      }
    },
    [insightItems, handlePageChange],
  );

  const handlePrevious = useCallback(() => {
    if (selectedIndex !== null && selectedIndex > 0) {
      const newIndex = selectedIndex - 1;
      setSelectedIndex(newIndex);
      handlePageChange(1);
    }
  }, [selectedIndex, handlePageChange]);

  const handleNext = useCallback(() => {
    if (selectedIndex !== null && selectedIndex < insightItems.length - 1) {
      const newIndex = selectedIndex + 1;
      setSelectedIndex(newIndex);
      handlePageChange(1);
    }
  }, [selectedIndex, insightItems.length, handlePageChange]);

  useEffect(() => {
    const handleKeyDown = (e: KeyboardEvent) => {
      if (selectedIndex === null) return;
      if (isSheetOpen) return;

      const target = e.target as HTMLElement;
      if (target.tagName === 'INPUT' || target.tagName === 'TEXTAREA' || target.isContentEditable) {
        return;
      }

      if (e.key === 'ArrowUp') {
        e.preventDefault();
        handlePrevious();
      } else if (e.key === 'ArrowDown') {
        e.preventDefault();
        handleNext();
      }
    };

    window.addEventListener('keydown', handleKeyDown);
    return () => window.removeEventListener('keydown', handleKeyDown);
  }, [selectedIndex, handlePrevious, handleNext, isSheetOpen]);

  const handleTicketClick = (ticket: VoiceTicket | ChatTicket | EmailTicket, index: number) => {
    setInsightTicketIndex(index);
    setIsSheetOpen(true);
  };

  if (!data || data.length === 0) {
    return (
      <div className="p-6 mb-6 bg-background-secondary text-center text-primary h-96 flex items-center justify-center rounded-xl">
        <p>No insight data available</p>
      </div>
    );
  }

  const chartData = insightItems.map((item) => ({
    name: item.title,
    value: item.expected_improvement || 0,
    description: item.description,
    ticketCount: item.ticket_ids?.length || 0,
    category: item.category,
    direction: InsightRun.improvement_direction,
  }));

  return (
    <div className="w-full h-full" ref={chartContainerRef}>
      <div className="mb-6 px-1">
        <h2 className="text-lg font-semibold text-primary">{header}</h2>
        <p className="text-sm mt-2 max-w-2xl text-secondary">
          {salesMode
            ? 'AI-powered analysis has identified these high-impact opportunities to improve your resolution rate. Each insight includes specific action items and expected ROI.'
            : 'Discover high-impact opportunities to improve your resolution rate. Click any insight to see affected conversations and actionable recommendations.'}
        </p>
      </div>

      <SalesMetricsCards
        ticketStatistics={InsightRun.ticket_statistics}
        totalImprovement={totalImprovement}
        insightCount={insightItems.length}
      />

      <div className="w-full">
        <WaterfallChart
          data={chartData}
          ticket_statistics={InsightRun.ticket_statistics}
          onItemClick={(item) => handleItemClick(item.name)}
          selectedIndex={selectedIndex}
        />
      </div>

      {currentImprovement && (
        <div
          ref={detailCardRef}
          className={`w-full mt-6 transition-opacity duration-150 ${
            selectedIndex !== null
              ? 'opacity-100'
              : 'opacity-0 pointer-events-none h-0 overflow-hidden'
          }`}
        >
          <InsightDetailCard
            key={`detail-${currentImprovement.id}`}
            item={currentImprovement}
            currentIndex={selectedIndex ?? 0}
            totalItems={insightItems.length}
            improvementDirection={InsightRun.improvement_direction}
            onPrevious={handlePrevious}
            onNext={handleNext}
            tickets={tickets}
            isTicketsLoading={isTicketsLoading}
            isTicketsFetching={isTicketsFetching}
            pagination={pagination}
            sortBy={insightsTicketTableFilter.sort_by}
            sortOrder={insightsTicketTableFilter.sort_order}
            onTicketClick={handleTicketClick}
            onPageChange={handlePageChange}
            onRowsPerPageChange={handleRowsPerPageChange}
            onSort={handleSortColumn}
            salesMode={salesMode}
          />
        </div>
      )}

      {selectedIndex !== null && currentImprovement && (
        <TicketSheet
          isOpen={isSheetOpen}
          onClose={() => {
            setInsightTicketIndex(null);
            setIsSheetOpen(false);
          }}
          pagination={{
            currentPage: pagination.page,
            totalPages: pagination.total_pages || 1,
            onPageChange: handlePageChange,
            rowsPerPage: pagination.items_per_page || 10,
          }}
          ticketIndexAtom={selectedInsightsTableTicketIndexAtom}
          ticketAtom={selectedInsightsTableTicketAtom}
          tickets={tickets}
          enableKeyboardNavigation={true}
        />
      )}
    </div>
  );
};

export default InsightItemsBreakoutChart;
