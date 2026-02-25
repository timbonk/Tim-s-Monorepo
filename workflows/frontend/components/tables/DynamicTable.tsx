'use client';

import React, { useRef, useState, useEffect, useCallback, ReactNode } from 'react';
import {
  Table,
  TableBody,
  TableHeader,
  TableHead,
  TableRow,
  TableCell,
} from '@/components/ui/table';
import { PaginationWrapper } from '@/components/ui/pagination';
import { EmptyCard } from '@/app/components/cards/emptyCard';
import {
  SearchX,
  LucideIcon,
  ChevronUp,
  ChevronDown,
  Copy,
  ExternalLink,
  ChevronRight,
} from 'lucide-react';
import { stringToSentenceCase } from '@/lib/strings/stringToSentenceCase';
import { TableRowsLoader } from '@/app/components/tables/TableRowsLoader';
import { toast } from 'sonner';
import { Checkbox } from '@/components/ui/checkbox';

// Generic type for table data
interface TableColumn<T> {
  key: string;
  header?: string;
  className?: string;
  isHidden?: boolean;
  isDataHidden?: boolean;
  isAdditionalRow?: boolean;
  width?: string; // Specific width for this column
}

interface DynamicTableProps<T extends object> {
  // Data
  fullData?: T[];
  data: T[];
  columns: TableColumn<T>[];
  isLoading?: boolean;
  isFetching?: boolean;
  emptyState?: {
    header?: string;
    description?: string;
    icon?: LucideIcon;
  };
  onRowClick?: (item: T, index: number) => void;
  CellComponent?: React.ComponentType<{
    value: any;
    cellKey: string;
    rowIndex: number;
    columnIndex: number;
    width?: string;
    style?: React.CSSProperties;
    copyable?: boolean;
    isPrimaryColumn?: boolean;
    isExternalLink?: boolean;
    isInternalLink?: boolean;
    fullData?: any;
    isSecondary?: boolean;
    isAdditionalRow?: boolean;
    additionalRowType?: string;
    isLastAdditionalRow?: boolean;
  }>;
  headerSection?: ReactNode;
  pagination?: {
    currentPage: number;
    totalPages: number;
    rowsPerPage: number;
    onPageChange: (page: number) => void;
    onRowsPerPageChange: (rows: number) => void;
    totalFiltered?: number;
    totalUnfiltered?: number;
    hideCount?: boolean;
    entitySingular: string;
    entityPlural: string;
  } | null;
  className?: string;
  containerClassName?: string;
  tableContainerClassName?: string;
  rowClassName?: string | ((item: T, index: number) => string);
  isSecondaryRow?: (item: T, index: number) => boolean;
  columnWidths?: {
    default?: string; // Default width for all columns if not specified
    min?: string; // Minimum width for all columns
  };
  sortableColumns?: string[];
  sortField?: string | null;
  sortDirection?: 'asc' | 'desc';
  onSort?: (field: string) => void;
  headerMapping?: Record<string, string>;
  copyableColumns?: string[]; // Columns that support copying
  externalLinkColumns?: string[]; // Columns that should show an external link button
  internalLinkColumns?: string[]; // Columns that should show an internal link underline
  primaryColumns?: string[]; // Columns that should use primary text color
  // Additional rows support
  additionalRows?: {
    type: string;
    field: keyof T;
    condition?: (item: T) => boolean;
    editable?: boolean;
    label?: string;
  }[];
  // Selection props
  selectionEnabled?: boolean;
  selectedIds?: string[];
  idField?: keyof T;
  onSelectAll?: (checked: boolean) => void;
  onSelectItem?: (id: string, checked: boolean) => void;
  // Header behavior
  stickyHeader?: boolean; // Whether header should be sticky (default: true)
  // Drag and drop support
  enableDrag?: boolean; // Whether rows can be dragged
  getDragData?: (item: T, index: number) => any; // Function to get data for drag event
}

export const DynamicTable = <T extends object>({
  fullData,
  data,
  columns,
  isLoading = false,
  isFetching = false,
  emptyState = {
    header: 'No results found',
    description: 'Try adjusting your search or filter terms',
    icon: SearchX,
  },
  onRowClick,
  CellComponent,
  headerSection,
  pagination,
  className = '',
  containerClassName = 'space-y-2 w-full flex flex-col h-full max-w-full',
  tableContainerClassName = 'rounded-md overflow-hidden flex-1',
  rowClassName = 'hover:bg-hover hover:border-b hover:border-border transition-colors cursor-pointer h-12',
  isSecondaryRow,
  columnWidths = { default: 'auto' },
  sortableColumns = [],
  sortField = null,
  sortDirection = 'desc',
  onSort,
  headerMapping,
  copyableColumns = [],
  externalLinkColumns = [],
  internalLinkColumns = [],
  primaryColumns = [],
  // Additional rows support
  additionalRows = [],
  // Selection props
  selectionEnabled = false,
  selectedIds = [],
  idField = 'id' as keyof T,
  onSelectAll,
  onSelectItem,
  // Header behavior
  stickyHeader = true,
  // Drag and drop support
  enableDrag = false,
  getDragData,
}: DynamicTableProps<T>) => {
  // References for all major sections
  const rootRef = useRef<HTMLDivElement>(null);
  const headerSectionRef = useRef<HTMLDivElement>(null);
  const tableHeaderRef = useRef<HTMLTableSectionElement>(null);
  const tableBodyRef = useRef<HTMLDivElement>(null);
  const paginationRef = useRef<HTMLDivElement>(null);

  const [bodyHeight, setBodyHeight] = useState<number>(0);
  const [fixedLayout, setFixedLayout] = useState<boolean>(false);

  // Store the initial columns in a ref to preserve them
  const initialColumnsRef = useRef<TableColumn<T>[]>([]);

  // Expanded rows state
  const [expandedRows, setExpandedRows] = useState<Set<number>>(new Set());

  // Update the ref whenever columns change and are not empty
  useEffect(() => {
    if (columns.length > 0) {
      initialColumnsRef.current = columns;
    }
  }, [columns]);

  // Use stored columns if current columns are empty
  const effectiveColumns = columns.length > 0 ? columns : initialColumnsRef.current;

  // Function to calculate available height for the table body
  const calculateAvailableHeight = useCallback(() => {
    if (!rootRef.current) return;

    // Get total available height of the container
    const rootHeight = rootRef.current.clientHeight;

    // Calculate heights of other elements
    const headerSectionHeight = headerSectionRef.current?.offsetHeight || 0;
    const tableHeaderHeight = 0;
    const paginationHeight = paginationRef.current?.offsetHeight || 0;

    // Add a small buffer for pagination spacing (15px)
    const availableHeight =
      rootHeight - headerSectionHeight - tableHeaderHeight - paginationHeight - 15;

    // Ensure minimum reasonable height
    const newHeight = Math.max(availableHeight, 200);

    // Update the body height
    setBodyHeight(newHeight);

    // Apply directly to the element - newHeight already accounts for header height
    if (tableBodyRef.current) {
      tableBodyRef.current.style.height = `${newHeight}px`;
    }

    // Set fixed layout after initial calculation
    if (!fixedLayout) {
      setFixedLayout(true);
    }
  }, [fixedLayout, pagination, headerSection, stickyHeader]);

  // Initialize height on mount and set up resize listeners
  useEffect(() => {
    // Calculate the height initially after a small delay to ensure DOM is ready
    const initialTimer = setTimeout(calculateAvailableHeight, 100);

    // Set up resize listener
    window.addEventListener('resize', calculateAvailableHeight);

    // Clean up
    return () => {
      clearTimeout(initialTimer);
      window.removeEventListener('resize', calculateAvailableHeight);
    };
  }, [calculateAvailableHeight]);

  // Recalculate when dependencies change, but only if layout is not fixed yet
  useEffect(() => {
    if (!fixedLayout || !data.length) {
      calculateAvailableHeight();
    }
  }, [fixedLayout, isLoading, isFetching, data.length, headerSection, calculateAvailableHeight]);

  // Reset fixed layout when pagination changes
  useEffect(() => {
    if (pagination) {
      setFixedLayout(false);
      calculateAvailableHeight();
    }
  }, [pagination?.currentPage, pagination?.rowsPerPage]);

  // Calculate column widths
  const getColumnStyle = useCallback(
    (column: TableColumn<T>, index: number) => {
      // If column has specific width, use it
      if (column.width) {
        return { width: column.width };
      }

      // If default width is provided, use it
      if (columnWidths.default) {
        return { width: columnWidths.default };
      }

      // Default to equal distribution
      return { width: `${100 / effectiveColumns.length}%` };
    },
    [columnWidths, effectiveColumns.length],
  );

  // Function to copy text to clipboard
  const copyToClipboard = (text: string) => {
    navigator.clipboard.writeText(text).then(
      () => {
        toast.success('Copied to clipboard');
      },
      (err) => {
        console.error('Could not copy text: ', err);
        toast.error('Failed to copy');
      },
    );
  };

  // Function to open external link
  const openExternalLink = (url: string) => {
    window.open(url, '_blank', 'noopener,noreferrer');
  };

  // Helper to check if a row has additionalRows
  const hasAdditionalRows = (item: T) =>
    additionalRows &&
    additionalRows.some((row) => {
      const shouldShow = row.condition ? row.condition(item) : (item as any)[row.field];
      return shouldShow;
    });

  // Toggle expand/collapse
  const toggleRow = (rowIndex: number) => {
    setExpandedRows((prev) => {
      const newSet = new Set(prev);
      if (newSet.has(rowIndex)) {
        newSet.delete(rowIndex);
      } else {
        newSet.add(rowIndex);
      }
      return newSet;
    });
  };

  // Render table headers with calculated widths
  const renderTableHeaders = () => {
    return (
      <TableHeader ref={tableHeaderRef}>
        <TableRow
          className={`bg-background-secondary backdrop-blur-xl border-b border-border ${stickyHeader ? 'sticky top-0 z-10' : ''}`}
        >
          {/* Chevron column header (empty) */}
          {additionalRows && additionalRows.length > 0 && (
            <TableHead className="w-[32px] p-0 m-0" />
          )}
          {/* Selection column header */}
          {selectionEnabled && onSelectAll && (
            <TableHead className="w-[40px] text-center">
              <div className="flex justify-center items-center">
                <Checkbox
                  checked={
                    data.length > 0 &&
                    data?.every((item) => selectedIds.includes(String(item[idField])))
                  }
                  onCheckedChange={(checked) => onSelectAll(checked as boolean)}
                  onClick={(e) => e.stopPropagation()}
                />
              </div>
            </TableHead>
          )}
          {effectiveColumns.map((column, index) => {
            // Skip hidden columns and additional row columns
            if (column.isDataHidden || column.isAdditionalRow) return null;

            const style = getColumnStyle(column, index);
            const isFirstColumn = index === 0;
            const isSortable = sortableColumns?.length > 0 && sortableColumns.includes(column.key);
            // const isCurrentSortField = sortField === column.key;
            const isCurrentSortField =
              sortField === column.key ||
              (headerMapping &&
                sortField &&
                column.key === Object.keys(headerMapping).find((key) => sortField.includes(key)));

            const headerClasses =
              column.className || `text-left pl-4 ${!isFirstColumn && isSortable ? 'bg-none' : ''}`;

            // Determine which sort icon to show
            const SortIcon =
              isCurrentSortField && sortDirection === 'asc' ? ChevronUp : ChevronDown;

            // Get header text from mapping, fallback to column.header or formatted key
            const headerText =
              headerMapping?.[column.key] || column.header || stringToSentenceCase(column.key);

            const headerStyle: React.CSSProperties = {
              color: 'var(--color-gray-gray-11, #646464)',
              fontFeatureSettings: "'ss11' on, 'cv09' on, 'liga' off, 'calt' off",
              fontSize: 'var(--font-size-size-3, 12px)',
              fontStyle: 'normal',
              fontWeight: 'var(--font-weight-medium, 500)' as any,
              lineHeight: 'var(--font-height-height-2, 16px)',
            };

            const sortableHeaderStyle: React.CSSProperties = {
              fontFeatureSettings: headerStyle.fontFeatureSettings,
              fontSize: headerStyle.fontSize,
              fontStyle: headerStyle.fontStyle,
              fontWeight: headerStyle.fontWeight,
              lineHeight: headerStyle.lineHeight,
            };

            return (
              <TableHead key={column.key} className={headerClasses} style={style}>
                <div
                  className="truncate flex items-center h-full text-left"
                  style={{ color: 'var(--color-gray-gray-11, #646464)' }}
                >
                  <span
                    className={
                      isSortable
                        ? `cursor-pointer flex items-center hover:text-primary ${isCurrentSortField ? 'text-primary' : ''}`
                        : ''
                    }
                    style={isSortable ? sortableHeaderStyle : headerStyle}
                    onClick={isSortable ? () => onSort?.(column.key) : undefined}
                  >
                    {column.isDataHidden || column.isHidden ? '' : stringToSentenceCase(headerText)}
                    {isSortable && <SortIcon className={`ml-1 h-4 w-4`} />}
                  </span>
                </div>
              </TableHead>
            );
          })}
        </TableRow>
      </TableHeader>
    );
  };

  // Default cell renderer with calculated widths and copy functionality
  const DefaultCell = ({
    value,
    columnIndex,
    column,
    isSecondary,
  }: {
    value: any;
    columnIndex: number;
    column: TableColumn<T>;
    isSecondary?: boolean;
  }) => {
    const style = getColumnStyle(column, columnIndex);
    const isCopyable = copyableColumns.includes(column.key);
    const isExternalLink = externalLinkColumns.includes(column.key);
    const isPrimary = primaryColumns.includes(column.key);
    const displayValue = value !== undefined && value !== null ? String(value) : '—';
    const isEmpty = !value || value === '-' || displayValue === '—';

    const textColorClass = isSecondary
      ? 'text-secondary'
      : isPrimary
        ? 'text-primary'
        : 'text-secondary';

    return (
      <TableCell className="text-left pl-4" style={style}>
        {isCopyable && !isEmpty ? (
          <div className="truncate relative group/copy hover:bg-muted/30 rounded">
            <span
              className={`inline-flex items-center ${textColorClass}`}
              style={{ maxWidth: 'calc(100% - 8px)' }}
            >
              <span className="truncate">{displayValue}</span>
              <button
                onClick={(e) => {
                  e.stopPropagation();
                  copyToClipboard(String(value));
                }}
                className="ml-2 opacity-0 group-hover/copy:opacity-100 transition-opacity"
                title="Copy to clipboard"
              >
                <Copy className="h-3.5 w-3.5 text-secondary hover:text-primary" />
              </button>
            </span>
          </div>
        ) : isExternalLink && !isEmpty ? (
          <div className="truncate relative group/link hover:bg-muted/30 rounded">
            <span
              className={`inline-flex items-center ${textColorClass}`}
              style={{ maxWidth: 'calc(100% - 20px)' }}
            >
              <span className="truncate">{displayValue}</span>
              <button
                onClick={(e) => {
                  e.stopPropagation();
                  openExternalLink(String(value));
                }}
                className="ml-2 opacity-0 group-hover/link:opacity-100 transition-opacity"
                title="Open link"
              >
                <ExternalLink className="h-3.5 w-3.5 text-blue-500 hover:text-blue-400" />
              </button>
            </span>
          </div>
        ) : (
          <div className="truncate">
            <div className={`truncate ${textColorClass}`}>{displayValue}</div>
          </div>
        )}
      </TableCell>
    );
  };

  // Render table body with calculated widths
  const renderTableBody = () => {
    return (
      <TableBody>
        {data.map((item, rowIndex) => {
          const baseRowClass =
            typeof rowClassName === 'function' ? rowClassName(item, rowIndex) : rowClassName;

          const isSecondary = isSecondaryRow?.(item, rowIndex);
          const rowClass =
            additionalRows.length > 0
              ? baseRowClass
                  .replace('h-12', 'h-auto')
                  .replace('hover:bg-hover', '')
                  .replace('hover:border-b', '')
                  .replace('hover:border-white/20', '')
              : baseRowClass;
          // Only apply background for secondary rows, regular rows will use hover effect
          // Use CSS class instead of inline style so hover can override it
          const secondaryBgClass = isSecondary ? 'bg-background-secondary' : '';
          const rowStyle = {};

          const itemId = String(item[idField]);
          const isSelected = selectedIds.includes(itemId);
          const showChevron = hasAdditionalRows(item);
          const isExpanded = expandedRows.has(rowIndex);

          return (
            <React.Fragment key={rowIndex}>
              {/* Main row */}
              <TableRow
                className={
                  additionalRows?.length === 0
                    ? `row-main group/row ${rowClass} ${secondaryBgClass || 'bg-transparent'} border-b cursor-pointer hover:bg-hover transition-colors`
                    : `row-main group/row ${rowClass} ${secondaryBgClass || 'bg-transparent'} ${showChevron && !isExpanded ? 'border-b' : 'border-0'}`
                }
                style={rowStyle}
                onClick={onRowClick ? () => onRowClick(item, rowIndex) : undefined}
                draggable={enableDrag}
                onDragStart={
                  enableDrag && getDragData
                    ? (e) => {
                        e.stopPropagation();
                        const dragData = getDragData(item, rowIndex);
                        e.dataTransfer.setData('application/json', JSON.stringify(dragData));
                        e.dataTransfer.effectAllowed = 'copy';
                      }
                    : undefined
                }
              >
                {/* Chevron cell */}
                {additionalRows && additionalRows.length > 0 && (
                  <TableCell className="w-[32px] p-0 m-0 align-middle">
                    {showChevron ? (
                      <button
                        className={`flex items-center justify-center w-full h-full transition-transform duration-200 ${isExpanded ? 'rotate-90' : 'rotate-0'}`}
                        onClick={(e) => {
                          e.stopPropagation();
                          toggleRow(rowIndex);
                        }}
                        aria-label={isExpanded ? 'Collapse row' : 'Expand row'}
                      >
                        <ChevronRight className="h-4 w-4 text-secondary" />
                      </button>
                    ) : null}
                  </TableCell>
                )}
                {/* Selection checkbox cell */}
                {selectionEnabled && onSelectItem && (
                  <TableCell className="w-[40px] text-center">
                    <div className="flex justify-center items-center">
                      <Checkbox
                        checked={isSelected}
                        onCheckedChange={(checked) => onSelectItem(itemId, checked as boolean)}
                        onClick={(e) => e.stopPropagation()}
                      />
                    </div>
                  </TableCell>
                )}
                {effectiveColumns.map((column, colIndex) => {
                  // Skip hidden columns and additional row columns
                  if (column.isDataHidden || column.isAdditionalRow) return null;

                  // Get the value from the item
                  const value =
                    column.key.includes('.') && !(column.key in item)
                      ? column.key.split('.').reduce((obj, key) => obj && obj[key], item as any)
                      : (item as any)[column.key];

                  return CellComponent ? (
                    <CellComponent
                      key={`${rowIndex}-${column.key}`}
                      value={value}
                      cellKey={column.key}
                      rowIndex={rowIndex}
                      columnIndex={colIndex}
                      style={getColumnStyle(column, colIndex)}
                      copyable={copyableColumns?.includes(column.key)}
                      isPrimaryColumn={primaryColumns.includes(column.key)}
                      isExternalLink={externalLinkColumns.includes(column.key)}
                      isInternalLink={internalLinkColumns.includes(column.key)}
                      fullData={fullData?.[rowIndex]}
                      isSecondary={isSecondary}
                      isAdditionalRow={false}
                      additionalRowType={undefined}
                      isLastAdditionalRow={false}
                    />
                  ) : (
                    <DefaultCell
                      key={`${rowIndex}-${column.key}`}
                      value={value}
                      columnIndex={colIndex}
                      column={column}
                      isSecondary={isSecondary}
                    />
                  );
                })}
              </TableRow>

              {/* Additional rows (only if expanded) */}
              {showChevron &&
                isExpanded &&
                additionalRows.map((row, additionalIndex) => {
                  const shouldShow = row.condition ? row.condition(item) : (item as any)[row.field];
                  if (!shouldShow) return null;
                  return (
                    <TableRow
                      key={`${rowIndex}-${row.type}`}
                      className={`${additionalIndex === additionalRows.length - 1 ? 'border-b' : 'border-0'}`}
                    >
                      {/* Chevron cell (empty for alignment) */}
                      <TableCell className="w-[32px] p-0 m-0" />
                      {/* Selection checkbox cell (empty for alignment) */}
                      {selectionEnabled && onSelectItem && (
                        <TableCell className="w-[40px] p-0 m-0" />
                      )}
                      {/* Single cell spanning all columns */}
                      <TableCell
                        colSpan={
                          effectiveColumns.filter(
                            (col) => !col.isDataHidden && !col.isAdditionalRow,
                          ).length
                        }
                        className="text-left pl-4 pr-4 text-xs border-t-0 align-top"
                      >
                        {CellComponent ? (
                          <CellComponent
                            value={(item as any)[row.field]}
                            cellKey={row.type}
                            rowIndex={rowIndex}
                            columnIndex={0}
                            style={{}}
                            copyable={false}
                            isPrimaryColumn={false}
                            isExternalLink={false}
                            isInternalLink={false}
                            fullData={fullData?.[rowIndex]}
                            isSecondary={isSecondary}
                            isAdditionalRow={true}
                            additionalRowType={row.type}
                            isLastAdditionalRow={additionalIndex === additionalRows.length - 1}
                          />
                        ) : (
                          <div className="flex flex-col gap-1 pl-0 pr-0">
                            <span className="font-medium text-primary">
                              {row.label || stringToSentenceCase(row.type)}:
                            </span>
                            <span className="text-secondary">{(item as any)[row.field]}</span>
                          </div>
                        )}
                      </TableCell>
                    </TableRow>
                  );
                })}
            </React.Fragment>
          );
        })}
      </TableBody>
    );
  };

  return (
    <div className={containerClassName} ref={rootRef}>
      {headerSection && (
        <div ref={headerSectionRef} className="w-full">
          {headerSection}
        </div>
      )}

      {/* Loading State */}
      {isLoading || (isFetching && !data.length) ? (
        <div
          ref={tableBodyRef}
          className="overflow-auto w-full"
          style={{ height: `${bodyHeight}px` }}
        >
          <Table className={`w-full table-fixed ${className}`}>
            <TableRowsLoader containerHeight={bodyHeight} isHeaderLoader={true} />
          </Table>
        </div>
      ) : isFetching ? (
        <div className={tableContainerClassName}>
          <div
            ref={tableBodyRef}
            className={`overflow-auto w-full ${stickyHeader ? '[&>div]:overflow-visible' : ''}`}
            style={{ height: `${bodyHeight}px` }}
          >
            <Table className={`w-full table-fixed ${className}`}>
              {renderTableHeaders()}
              <TableRowsLoader containerHeight={bodyHeight} />
            </Table>
          </div>
        </div>
      ) : data.length > 0 ? (
        <div className={tableContainerClassName}>
          <div
            ref={tableBodyRef}
            className={`overflow-auto w-full ${stickyHeader ? '[&>div]:overflow-visible' : ''}`}
            style={{ height: `${bodyHeight}px` }}
          >
            <Table className={`w-full table-fixed ${className}`}>
              {renderTableHeaders()}
              {renderTableBody()}
            </Table>
          </div>
        </div>
      ) : (
        <div className={tableContainerClassName}>
          <div
            ref={tableBodyRef}
            className={`overflow-auto w-full ${stickyHeader ? '[&>div]:overflow-visible' : ''}`}
            style={{ height: `${bodyHeight}px` }}
          >
            <Table className={`w-full table-fixed ${className}`}>{renderTableHeaders()}</Table>
            <EmptyCard
              header={emptyState.header || 'No results found'}
              description={emptyState.description || 'Try adjusting your search or filter terms'}
              icon={emptyState.icon || SearchX}
              className="h-auto w-full mt-16"
            />
          </div>
        </div>
      )}

      {/* Pagination - now with fixed positioning */}
      {!isLoading && pagination && data?.length > 0 && (
        <div ref={paginationRef} className="w-full mt-2 sticky bottom-0 z-10 px-16">
          <PaginationWrapper
            currentPage={pagination.currentPage}
            totalPages={pagination.totalPages}
            totalFiltered={pagination.totalFiltered}
            totalUnfiltered={pagination.totalUnfiltered}
            onPageChange={pagination.onPageChange}
            rowsPerPage={pagination.rowsPerPage}
            onRowsPerPageChange={pagination.onRowsPerPageChange}
            hideCount={pagination.hideCount}
            entitySingular={pagination.entitySingular}
            entityPlural={pagination.entityPlural}
          />
        </div>
      )}
    </div>
  );
};
