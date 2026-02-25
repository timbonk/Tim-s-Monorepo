import { get } from 'lodash-es';
import React, { Key } from 'react';

import { SortDirection } from '@/packages/utils';

import {
  IconArrowDownOutline12,
  IconArrowUpOutline12,
  IconChevronExpandYOutline12,
} from '../Icons';
import * as TablePrimitives from './primitives';
import * as styles from './Table.css';
import {
  ALL_ROWS_EXPANDED,
  ALL_ROWS_SELECTED,
  ExpandedContent,
  ExpandedRow,
  ExpandedRowItem,
  LoaderRow,
  TableColumn,
} from './types';

export const getSortMeta = (
  prevSortField: string,
  nextSortField: string,
  sortDirection?: SortDirection,
) => {
  const isCurrentFieldSorted = prevSortField === nextSortField;
  const nextSortDirection = isCurrentFieldSorted
    ? sortDirection === SortDirection.ASC
      ? SortDirection.DESC
      : SortDirection.ASC
    : SortDirection.ASC;

  const { SortIcon, ariaSort } = isCurrentFieldSorted
    ? sortDirection === SortDirection.ASC
      ? { SortIcon: IconArrowUpOutline12, ariaSort: 'ascending' as const }
      : { SortIcon: IconArrowDownOutline12, ariaSort: 'descending' as const }
    : { SortIcon: IconChevronExpandYOutline12, ariaSort: 'none' as const };

  return {
    isCurrentFieldSorted,
    nextSortDirection,
    SortIcon,
    ariaSort,
  };
};

export const getRowKey = <T extends object>(
  row: ExpandedRowItem<T>,
  rowKey: keyof T | ((row: T) => string),
) => {
  if ((row as LoaderRow).isLoaderRow) return (row as LoaderRow).key;
  if ((row as ExpandedContent).isExpandedContent) return (row as ExpandedContent).key;

  const item = row as ExpandedRow<T>;
  return rowKey instanceof Function ? rowKey(item) : (get(item, rowKey)?.toString() ?? '');
};

const seededWidth = (row: number, col: number): number => {
  let hash = row * 131 + col * 524287 + 71;
  hash = ((hash << 13) ^ hash) >>> 0;
  hash = (hash * 15731 + 789221) >>> 0;
  return (hash % 81) + 10;
};

export const getLoaderRow = <T extends object>(
  enableSelection: boolean,
  enableRowExpansion: boolean,
  columns: readonly TableColumn<T>[],
  rowIndex: number,
) => {
  return (
    <>
      {enableSelection && (
        <TablePrimitives.Cell className={styles.selectionCell} justify="center">
          <div className={styles.skeleton} style={{ width: '100%' }} />
        </TablePrimitives.Cell>
      )}

      {enableRowExpansion && (
        <TablePrimitives.Cell className={styles.expandCell} justify="center">
          <div className={styles.skeleton} style={{ width: '100%' }} />
        </TablePrimitives.Cell>
      )}

      {columns.map((column, colIndex) => {
        const width = seededWidth(rowIndex, colIndex);
        return (
          <TablePrimitives.Cell key={column.dataKey as Key} justify={column.align || 'start'}>
            <div className={styles.skeleton} style={{ width: `${width}%` }} />
          </TablePrimitives.Cell>
        );
      })}
    </>
  );
};

export const isCurrentKeyIncluded = (
  currentKey: string,
  keys: Set<string> | typeof ALL_ROWS_EXPANDED | typeof ALL_ROWS_SELECTED,
) => {
  return keys === ALL_ROWS_EXPANDED
    ? true
    : keys === ALL_ROWS_SELECTED
      ? true
      : keys.has(currentKey);
};

export const isEmptyTableState = (
  state: Set<string> | typeof ALL_ROWS_EXPANDED | typeof ALL_ROWS_SELECTED,
) => {
  return state !== ALL_ROWS_EXPANDED && state !== ALL_ROWS_SELECTED && state.size === 0;
};
