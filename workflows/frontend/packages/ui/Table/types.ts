import { ReactNode } from 'react';

import { AnyPrimitive } from '@/packages/types';
import { SortDirection, SortFn } from '@/packages/utils';

export const ALL_ROWS_SELECTED = Symbol('all-rows-selected');
export const ALL_ROWS_EXPANDED = Symbol('all-rows-expanded');

export interface TableRecord {
  [key: string | number | symbol]: AnyPrimitive | AnyPrimitive[] | TableRecord | TableRecord[];
}

export type TableContext<T extends object> = {
  enableSelection?: boolean;
  enableRowExpansion?: boolean;
  columns: readonly TableColumn<T>[];
  onRowClick?: (item: T) => void;
  hasPagination?: boolean;
};

export interface TableColumn<T> {
  dataKey: keyof T;
  title: string;
  align?: 'start' | 'center' | 'end';
  width?: string;
  computedValue?: (value: T[keyof T], row: T) => unknown;
  render?: (value: unknown, row: T) => ReactNode;
  sortable?: boolean;
  sortFn?: SortFn;
}

export interface TableProps<T extends object> {
  className?: string;
  loading?: boolean;
  layout?: 'auto' | 'fixed';
  stickyHeader?: boolean;
  draggable?: boolean;
  /** Returns the data payload to attach to the drag event via `dataTransfer`. */
  getDragData?: (item: T) => Record<string, string>;
  onRowClick?: (item: T) => void;
  virtualize?: boolean;

  data: T[];
  rowKey: keyof T | ((row: T) => string);
  columns: readonly TableColumn<T>[];

  /**
   * Initial sort field, and a resync value — the internal sort state resets whenever
   * this prop changes. Sorting is enabled per-column via `TableColumn.sortable`.
   */
  sortField?: keyof T;
  /**
   * Initial sort direction, and a resync value — resets alongside `sortField` when
   * `sortField` changes.
   */
  sortDirection?: SortDirection;
  /**
   * Called with the new sort field and direction after every sort change.
   *
   * - **Uncontrolled** (omitted): the table manages sort state internally.
   * - **Controlled** (provided): the parent is expected to update `sortField` and
   *   `sortDirection` with the received values to keep the table in sync.
   */
  onSort?: (sortField: keyof T, sortDirection: SortDirection) => void;

  /**
   * Enables the row selection feature. When omitted, `selectedRowKeys` and
   * `onSelectionChange` are ignored.
   */
  enableSelection?: boolean;
  /**
   * Initial selected row keys, and a resync value — the internal selection state resets
   * whenever this prop changes. Pass `ALL_ROWS_SELECTED` to select all rows.
   */
  selectedRowKeys?: string[] | typeof ALL_ROWS_SELECTED;
  /**
   * Called with the new complete selection state after every change.
   *
   * - **Uncontrolled** (omitted): the table manages selection internally.
   * - **Controlled** (provided): the parent is expected to update `selectedRowKeys`
   *   with the received value to keep the table in sync.
   */
  onSelectionChange?: (selectedRowKeys: string[] | typeof ALL_ROWS_SELECTED) => void;

  /**
   * Enables the row expansion feature. When omitted, `expandedRowKeys`,
   * `getExpandedRowContent`, and `onRowExpansionChange` are ignored.
   */
  enableRowExpansion?: boolean;
  /**
   * Initial expanded row keys, and a resync value — the internal expansion state resets
   * whenever this prop changes. Pass `ALL_ROWS_EXPANDED` to expand all rows.
   */
  expandedRowKeys?: string[] | typeof ALL_ROWS_EXPANDED;
  /** Renders the content shown inside the expanded area for a given row. */
  getExpandedRowContent?: (row: T) => ReactNode;
  /**
   * Called with the new complete expansion state after every change.
   *
   * - **Uncontrolled** (omitted): the table manages expansion internally.
   * - **Controlled** (provided): the parent is expected to update `expandedRowKeys`
   *   with the received value to keep the table in sync.
   */
  onRowExpansionChange?: (expandedRowKeys: string[] | typeof ALL_ROWS_EXPANDED) => void;

  // Pagination
  pagination?:
    | ReactNode
    | ((paginationProps: {
        currentPage: number;
        totalRows: number;
        isTableConnect: boolean;
        onPageChange: (page: number) => void;
        onRowsPerPageChange: (rowsPerPage: number) => void;
      }) => ReactNode);

  // Empty state
  emptyContent?: ReactNode;
}

export type ExpandedRow<T extends object> = T & { __isExpanded?: boolean };
export type LoaderRow = {
  key: string;
  isLoaderRow: boolean;
};
export type ExpandedContent = {
  key: string;
  content: ReactNode;
  isExpandedContent: boolean;
};
export type ExpandedRowItem<T extends object> = ExpandedRow<T> | ExpandedContent | LoaderRow;
