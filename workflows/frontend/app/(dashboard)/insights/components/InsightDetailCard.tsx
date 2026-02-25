import React from 'react';
import { Card } from '@/components/ui/card';
import { Button } from '@/components/ui/button';
import { BodySmall, Heading5 } from '@/components/typography/brand';
import { ChevronLeft, ChevronRight, TrendingUp, Sparkles } from 'lucide-react';
import { InsightCategoryChip } from '@/components/chips/InsightCategoryChip';
import { formatPercentage } from '@/app/utils/numbers/formatPercentage';
import {
  InsightRunItem,
  InsightRunCategory,
  InsightImprovementDirection,
  SortBy,
  SortOrder,
} from '../types';
import { VoiceTicket, ChatTicket, EmailTicket } from '../../tickets/types';
import { InsightTicketsTable } from './InsightTicketsTable';
import { cn } from '@/lib/utils';

type Ticket = VoiceTicket | ChatTicket | EmailTicket;

interface InsightDetailCardProps {
  item: InsightRunItem;
  currentIndex: number;
  totalItems: number;
  improvementDirection: InsightImprovementDirection;
  onPrevious: () => void;
  onNext: () => void;
  tickets: Ticket[];
  isTicketsLoading: boolean;
  isTicketsFetching: boolean;
  pagination: {
    total: number;
    total_unfiltered: number;
    page: number;
    items_per_page: number;
    total_pages: number;
    has_next: boolean;
    has_previous: boolean;
  };
  sortBy: SortBy;
  sortOrder: SortOrder;
  onTicketClick: (ticket: Ticket, index: number) => void;
  onPageChange: (page: number) => void;
  onRowsPerPageChange: (rowsPerPage: number) => void;
  onSort: (field: string) => void;
  salesMode?: boolean;
}

export const InsightDetailCard: React.FC<InsightDetailCardProps> = ({
  item,
  currentIndex,
  totalItems,
  improvementDirection,
  onPrevious,
  onNext,
  tickets,
  isTicketsLoading,
  isTicketsFetching,
  pagination,
  sortBy,
  sortOrder,
  onTicketClick,
  onPageChange,
  onRowsPerPageChange,
  onSort,
  salesMode = false,
}) => {
  return (
    <Card className="bg-gradient-to-t from-neutral-400/10 dark:from-slate-500/10 to-transparent backdrop-blur-xl rounded-xl shadow-lg border border-border/30 hover:border-border/50 transition-all duration-200 overflow-hidden">
      {/* Header Section */}
      <div className="px-6 pt-6 pb-4 border-b border-border/30">
        <div className="flex items-center gap-3 mb-3 flex-wrap">
          {item.expected_improvement && (
            <span className="inline-flex items-center gap-1.5 text-sm font-medium text-green-400">
              <TrendingUp className="h-4 w-4" />
              <span>+{formatPercentage(item.expected_improvement)} Improvement</span>
            </span>
          )}
          {salesMode && currentIndex === 0 && (
            <span className="inline-flex items-center gap-1 text-xs font-semibold text-amber-300 bg-amber-500/10 border border-amber-500/20 rounded-full px-2 py-0.5 whitespace-nowrap">
              <Sparkles className="h-3 w-3" />
              <span>Highest Impact</span>
            </span>
          )}
        </div>

        <Heading5
          className={cn(
            'text-primary leading-tight mb-2',
            salesMode && currentIndex === 0 && 'text-xl',
          )}
        >
          {item.title || 'No insights available'}
        </Heading5>

        {item.description && (
          <BodySmall isSecondary={true} className="mb-4 leading-relaxed !text-secondary">
            {item.description}
          </BodySmall>
        )}

        <div className="flex items-center justify-between gap-4 flex-wrap">
          <div className="flex items-center gap-2 flex-wrap">
            {item.category !== InsightRunCategory.OTHER && (
              <InsightCategoryChip category={item.category} />
            )}
          </div>

          {/* Navigation Controls */}
          <div className="flex items-center gap-1">
            <Button
              variant="ghost"
              size="icon"
              onClick={onPrevious}
              disabled={currentIndex === 0 || totalItems === 0}
              aria-label="Previous insight"
              className="h-8 w-8 rounded-full hover:bg-accent/50 transition-colors"
              title="Previous insight (↑)"
            >
              <ChevronLeft className="h-4 w-4" />
            </Button>
            <BodySmall className="px-3 text-center min-w-[120px]" isSecondary={totalItems === 0}>
              Insight {currentIndex + 1} of {totalItems}
            </BodySmall>
            <Button
              variant="ghost"
              size="icon"
              onClick={onNext}
              disabled={currentIndex >= totalItems - 1}
              aria-label="Next insight"
              className="h-8 w-8 rounded-full hover:bg-accent/50 transition-colors"
              title="Next insight (↓)"
            >
              <ChevronRight className="h-4 w-4" />
            </Button>
          </div>
        </div>
      </div>

      {/* Action Items Section */}
      <div className="px-6 py-6 border-b border-border/30">
        <Heading5 className="text-primary mb-4">Action Items</Heading5>

        {item.action_items && item.action_items.length > 0 ? (
          <div className="space-y-4">
            {item.action_items.filter(Boolean).map((actionItem, index) => {
              const cleanedItem = actionItem.replace(/^\d+\.\s*/, '');
              return (
                <div key={index} className="flex items-center gap-4">
                  <div className="flex-shrink-0 w-8 h-8 rounded-full bg-primary/10 border border-primary/20 flex items-center justify-center">
                    <BodySmall className="text-primary font-semibold">{index + 1}</BodySmall>
                  </div>
                  <BodySmall isSecondary={true}>{cleanedItem}</BodySmall>
                </div>
              );
            })}
          </div>
        ) : (
          <BodySmall isSecondary={true}>No action items available</BodySmall>
        )}
      </div>

      {/* Associated Tickets Section */}
      <div className="px-6 py-6">
        <InsightTicketsTable
          tickets={tickets}
          isLoading={isTicketsLoading}
          isFetching={isTicketsFetching}
          pagination={pagination}
          sortBy={sortBy}
          sortOrder={sortOrder}
          onTicketClick={onTicketClick}
          onPageChange={onPageChange}
          onRowsPerPageChange={onRowsPerPageChange}
          onSort={onSort}
          salesMode={salesMode}
        />
      </div>
    </Card>
  );
};
