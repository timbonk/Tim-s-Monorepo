'use client';

import { formatNumber } from '@/app/utils/numbers';
import { cn } from '@/lib/utils';
import * as React from 'react';

const Pagination = ({
  className,
  size = 'default',
  ...props
}: React.ComponentProps<'nav'> & { size?: 'sm' | 'default' }) => (
  <nav
    role="navigation"
    aria-label="pagination"
    className={cn(
      'flex w-full items-center gap-2',
      size === 'sm' ? 'min-h-6' : 'min-h-7',
      className,
    )}
    {...props}
  />
);
Pagination.displayName = 'Pagination';

const PaginationContent = React.forwardRef<HTMLUListElement, React.ComponentProps<'ul'>>(
  ({ className, ...props }, ref) => (
    <ul ref={ref} className={cn('flex flex-row items-center gap-1', className)} {...props} />
  ),
);
PaginationContent.displayName = 'PaginationContent';

const PaginationItem = React.forwardRef<HTMLLIElement, React.ComponentProps<'li'>>(
  ({ className, ...props }, ref) => <li ref={ref} className={cn('', className)} {...props} />,
);
PaginationItem.displayName = 'PaginationItem';

const PAGINATION_BUTTON_SHADOW =
  'shadow-[0px_0px_0px_0.75px_rgba(0,0,0,0.1),0px_2px_3px_-2px_rgba(0,0,0,0.1),0px_3px_12px_-4px_rgba(0,0,0,0.1),0px_4px_16px_-8px_rgba(0,0,0,0.1)]';

type PaginationLinkProps = {
  isActive?: boolean;
} & {
  size?: 'sm' | 'default';
} & React.ComponentProps<'button'>;

const PaginationLink = ({ className, size = 'default', ...props }: PaginationLinkProps) => (
  <button
    className={cn(
      'inline-flex items-center justify-center bg-[#fcfcfc] font-medium text-[#202020] transition-colors',
      size === 'sm'
        ? 'h-6 rounded-md px-1.5 text-xs leading-4'
        : 'h-7 rounded-lg px-2 text-[13px] leading-4',
      'disabled:text-[#bbbbbb] disabled:cursor-not-allowed',
      'hover:bg-[#f5f5f5] disabled:hover:bg-[#fcfcfc]',
      PAGINATION_BUTTON_SHADOW,
      className,
    )}
    {...props}
  />
);
PaginationLink.displayName = 'PaginationLink';

const PaginationFirst = ({ className, ...props }: React.ComponentProps<typeof PaginationLink>) => (
  <PaginationLink aria-label="Go to first page" size="default" className={cn(className)} {...props}>
    First
  </PaginationLink>
);
PaginationFirst.displayName = 'PaginationFirst';

const PaginationPrevious = ({
  className,
  ...props
}: React.ComponentProps<typeof PaginationLink>) => (
  <PaginationLink
    aria-label="Go to previous page"
    size="default"
    className={cn(className)}
    {...props}
  >
    Previous
  </PaginationLink>
);
PaginationPrevious.displayName = 'PaginationPrevious';

const PaginationNext = ({ className, ...props }: React.ComponentProps<typeof PaginationLink>) => (
  <PaginationLink aria-label="Go to next page" size="default" className={cn(className)} {...props}>
    Next
  </PaginationLink>
);
PaginationNext.displayName = 'PaginationNext';

const PaginationLast = ({ className, ...props }: React.ComponentProps<typeof PaginationLink>) => (
  <PaginationLink aria-label="Go to last page" size="default" className={cn(className)} {...props}>
    Last
  </PaginationLink>
);
PaginationLast.displayName = 'PaginationLast';

interface PaginationProps {
  size?: 'sm' | 'default';
  currentPage: number;
  totalPages: number;
  onPageChange: (page: number) => void;
  rowsPerPage: number;
  onRowsPerPageChange: (rows: number) => void;
  totalFiltered?: number;
  totalUnfiltered?: number;
  hideCount?: boolean;
  entitySingular: string;
  entityPlural: string;
}

const PaginationWrapper: React.FC<PaginationProps> = ({
  size = 'default',
  currentPage,
  totalPages,
  onPageChange,
  rowsPerPage,
  onRowsPerPageChange: _onRowsPerPageChange,
  totalFiltered,
  totalUnfiltered: _totalUnfiltered,
  hideCount,
  entitySingular,
  entityPlural,
}) => {
  const safeTotalPages = Math.max(totalPages, 1);
  const safeCurrentPage = Math.min(Math.max(currentPage, 1), safeTotalPages);
  const hasTotalCount = typeof totalFiltered === 'number';
  const isPreviousDisabled = safeCurrentPage <= 1;
  const isNextDisabled = safeCurrentPage >= safeTotalPages;

  const viewingStart =
    hasTotalCount && totalFiltered > 0 ? (safeCurrentPage - 1) * rowsPerPage + 1 : 0;
  const viewingEnd = hasTotalCount ? Math.min(safeCurrentPage * rowsPerPage, totalFiltered) : 0;
  const entityLabel = totalFiltered === 1 ? entitySingular : entityPlural;
  const shouldShowSinglePageCount = hasTotalCount && totalFiltered <= rowsPerPage;

  return (
    <Pagination size={size} className="tabular-nums">
      <div className="flex h-7 min-w-0 flex-1 items-center gap-1.5 px-1.5 py-1.5">
        {hideCount || !hasTotalCount ? (
          <span className="whitespace-nowrap text-[13px] leading-4 text-[#646464]">
            Page {formatNumber(safeCurrentPage)} of {formatNumber(safeTotalPages)}
          </span>
        ) : shouldShowSinglePageCount ? (
          <span className="whitespace-nowrap text-[13px] leading-4 text-[#646464]">
            Viewing{' '}
            <span className="font-medium text-[#202020]">{formatNumber(totalFiltered)}</span>{' '}
            <span className="text-[#646464]">{entityLabel}</span>
          </span>
        ) : (
          <>
            <span className="whitespace-nowrap text-[13px] leading-4 text-[#646464]">Viewing</span>
            <span className="whitespace-nowrap text-[13px] font-medium leading-4 text-[#202020]">
              {formatNumber(viewingStart)}-{formatNumber(viewingEnd)}
            </span>
            <span className="whitespace-nowrap text-[13px] leading-4 text-[#646464]">of</span>
            <span className="whitespace-nowrap text-[13px] font-medium leading-4 text-[#202020]">
              {formatNumber(totalFiltered)}
            </span>
            <span className="whitespace-nowrap text-[13px] leading-4 text-[#646464]">
              {entityLabel}
            </span>
          </>
        )}
      </div>

      <PaginationContent className="shrink-0 gap-2">
        <PaginationItem>
          <PaginationPrevious
            onClick={() => onPageChange(Math.max(1, safeCurrentPage - 1))}
            disabled={isPreviousDisabled}
            size={size === 'sm' ? 'sm' : 'default'}
            type="button"
          />
        </PaginationItem>
        <PaginationItem>
          <PaginationNext
            onClick={() => onPageChange(Math.min(safeTotalPages, safeCurrentPage + 1))}
            disabled={isNextDisabled}
            size={size === 'sm' ? 'sm' : 'default'}
            type="button"
          />
        </PaginationItem>
      </PaginationContent>
    </Pagination>
  );
};

export {
  Pagination,
  PaginationContent,
  PaginationLink,
  PaginationItem,
  PaginationFirst,
  PaginationPrevious,
  PaginationNext,
  PaginationLast,
  PaginationWrapper,
};
