'use client';

import { get } from 'lodash-es';
import React, { Key, memo, useMemo, useRef, useState } from 'react';
import { TableVirtuoso } from 'react-virtuoso';

import { classNames } from '@/packages/styles/classNames';
import { tokens } from '@/packages/styles/tokens.css';
import { FROZEN_EMPTY_ARRAY, stopPropagation } from '@/packages/utils';

import { Button } from '../Button';
import { Checkbox } from '../Checkbox';
import { IconChevronRightOutline12, IconChevronUpOutline12 } from '../Icons';
import { Centered, Flex, FlexItem, ScrollableFlexItem } from '../Layout';
import { Truncate } from '../Truncate';
import { getLoaderRows } from './constants';
import { useTableExpansion } from './hooks/useTableExpansion';
import { useTablePagination } from './hooks/useTablePagination';
import { useTableScroll } from './hooks/useTableScroll';
import { useTableSelection } from './hooks/useTableSelection';
import { useTableSort } from './hooks/useTableSort';
import * as TablePrimitives from './primitives';
import * as styles from './Table.css';
import {
  ALL_ROWS_SELECTED,
  ExpandedContent,
  ExpandedRow,
  ExpandedRowItem,
  LoaderRow,
  TableContext,
  TableProps,
} from './types';
import {
  getLoaderRow,
  getRowKey,
  getSortMeta,
  isCurrentKeyIncluded,
  isEmptyTableState,
} from './utils';

const TableInner = <T extends object>({
  loading = false,
  layout = 'fixed',
  data,
  rowKey,
  columns,
  onRowClick,
  className = '',
  virtualize = true,

  enableSelection = false,
  selectedRowKeys = FROZEN_EMPTY_ARRAY<string>(),
  onSelectionChange,

  enableRowExpansion = false,
  expandedRowKeys = FROZEN_EMPTY_ARRAY<string>(),
  getExpandedRowContent,
  onRowExpansionChange,

  sortField: _sortField,
  sortDirection: _sortDirection,
  onSort,

  emptyContent,
  pagination,
}: TableProps<T>) => {
  const loadingData = useMemo(() => getLoaderRows(virtualize ? 40 : 5), [virtualize]);

  const hasPagination = !!pagination;
  const tableHeaderScrollRef = useRef<HTMLDivElement>(null);
  const tableBodyScrollRef = useRef<HTMLDivElement | null>(null);
  const [tableBodyScrollElement, setTableBodyScrollElement] = useState<HTMLDivElement | null>(null);

  const { selectedRows, toggleRowSelection, toggleAllRowsSelection } = useTableSelection({
    data,
    rowKey,
    enableSelection,
    selectedRowKeys,
    onSelectionChange,
  });

  let effectiveData: ExpandedRowItem<T>[] = data;
  const { sortField, sortDirection, sortedData, handleSort } = useTableSort({
    data: effectiveData as T[],
    columns,
    sortField: _sortField,
    sortDirection: _sortDirection,
    onSort,
  });
  effectiveData = sortedData;

  const { pageData, ...paginationProps } = useTablePagination({
    data: effectiveData as T[],
    pagination,
  });
  effectiveData = pageData;

  const { hasExpandedRows, dataWithExpandedRows, toggleRowExpansion, toggleAllRowsExpansion } =
    useTableExpansion({
      data: effectiveData as T[],
      rowKey,
      enableRowExpansion,
      expandedRowKeys,
      getExpandedRowContent,
      onRowExpansionChange,
    });
  effectiveData = dataWithExpandedRows;

  if (loading) {
    effectiveData = loadingData;
  }

  // Sync horizontal scroll between body and header and get body scrollbar width
  const scrollbarWidth = useTableScroll(tableBodyScrollRef, tableHeaderScrollRef);

  const tableContext: TableContext<T> = useMemo(
    () => ({
      enableSelection,
      enableRowExpansion,
      columns,
      onRowClick,
      hasPagination,
    }),
    [onRowClick, enableSelection, enableRowExpansion, columns, hasPagination],
  );

  const renderTableHeaders = () => {
    return (
      <TablePrimitives.Row context={tableContext}>
        {enableSelection && (
          <TablePrimitives.HeaderCell className={styles.selectionCell} justify="center">
            <Flex vertical alignY="center" align="center">
              <Checkbox
                checked={
                  isEmptyTableState(selectedRows)
                    ? false
                    : selectedRows === ALL_ROWS_SELECTED
                      ? true
                      : 'indeterminate'
                }
                onCheckedChange={toggleAllRowsSelection}
                onClick={stopPropagation}
                aria-label="Select all rows"
              />
            </Flex>
          </TablePrimitives.HeaderCell>
        )}

        {enableRowExpansion && (
          <TablePrimitives.HeaderCell className={styles.expandCell} justify="center">
            <Flex vertical alignY="center" align="center">
              {hasExpandedRows ? (
                <Button
                  variant="ghost"
                  size="xs"
                  rightIcon={<IconChevronUpOutline12 />}
                  tooltip="Collapse all rows"
                  aria-label="Collapse all rows"
                  onClick={(event) => {
                    stopPropagation(event);
                    toggleAllRowsExpansion(false);
                  }}
                />
              ) : (
                <Button
                  variant="ghost"
                  size="xs"
                  rightIcon={<IconChevronRightOutline12 />}
                  tooltip="Expand all rows"
                  aria-label="Expand all rows"
                  onClick={(event) => {
                    stopPropagation(event);
                    toggleAllRowsExpansion(true);
                  }}
                />
              )}
            </Flex>
          </TablePrimitives.HeaderCell>
        )}

        {columns.map((column) => {
          const { nextSortDirection, ariaSort, SortIcon } = getSortMeta(
            sortField as string,
            column.dataKey as string,
            sortDirection,
          );

          return (
            <TablePrimitives.HeaderCell
              key={column.dataKey as Key}
              justify="start"
              aria-sort={ariaSort}
            >
              {column.sortable ? (
                <Button
                  className={classNames(
                    styles.tableHeaderCellButton,
                    'w-full justify-start text-left',
                  )}
                  variant="ghost"
                  size="xs"
                  tooltip={`Sort by ${column.title}`}
                  aria-label={`Sort by ${column.title}`}
                  onClick={(event) => {
                    stopPropagation(event);
                    handleSort(column.dataKey, nextSortDirection);
                  }}
                  rightIcon={<SortIcon className={styles.sortIcon} />}
                >
                  <Truncate>{column.title}</Truncate>
                </Button>
              ) : (
                <span className={styles.tableHeaderCellContent}>
                  <Truncate>{column.title}</Truncate>
                </span>
              )}
            </TablePrimitives.HeaderCell>
          );
        })}
      </TablePrimitives.Row>
    );
  };

  const getRowContent = (_item: ExpandedRowItem<T>, rowIndex: number) => {
    if ((_item as LoaderRow).isLoaderRow)
      return getLoaderRow(enableSelection, enableRowExpansion, columns, rowIndex);

    const isExpandedContent = (_item as ExpandedContent).isExpandedContent;
    if (isExpandedContent) {
      return (
        <TablePrimitives.Cell colSpan={100} className={styles.expandedContent}>
          {(_item as ExpandedContent).content}
        </TablePrimitives.Cell>
      );
    }

    const item = _item as ExpandedRow<T>;
    const currentRowKey = getRowKey(item, rowKey);
    const isSelected = isCurrentKeyIncluded(currentRowKey, selectedRows);
    const isExpanded = item.__isExpanded;

    return (
      <>
        {enableSelection && (
          <TablePrimitives.Cell className={styles.selectionCell} justify="center">
            <Checkbox
              checked={isSelected}
              onCheckedChange={(checked) => toggleRowSelection(item, checked as boolean)}
              onClick={stopPropagation}
              aria-label="Select row"
            />
          </TablePrimitives.Cell>
        )}

        {enableRowExpansion && (
          <TablePrimitives.Cell className={styles.expandCell} justify="center">
            <Button
              variant="ghost"
              size="xs"
              rightIcon={isExpanded ? <IconChevronUpOutline12 /> : <IconChevronRightOutline12 />}
              tooltip={isExpanded ? 'Collapse row' : 'Expand row'}
              aria-label={isExpanded ? 'Collapse row' : 'Expand row'}
              onClick={(event) => {
                stopPropagation(event);
                toggleRowExpansion(item, !isExpanded);
              }}
            />
          </TablePrimitives.Cell>
        )}

        {columns.map((column) => {
          const value = get(item, column.dataKey as string);
          return (
            <TablePrimitives.Cell key={column.dataKey as Key} justify={column.align || 'start'}>
              {column.render ? (
                column.render(column.computedValue?.(value, item) ?? value, item)
              ) : (
                <Truncate>{value?.toString()}</Truncate>
              )}
            </TablePrimitives.Cell>
          );
        })}
      </>
    );
  };

  const renderTableBody = () => {
    if (!virtualize) {
      return (
        <TablePrimitives.Table layout={layout} context={tableContext}>
          <TablePrimitives.Body>
            {effectiveData.map((item, index) => (
              <TablePrimitives.Row key={getRowKey(item, rowKey)} context={tableContext} item={item}>
                {getRowContent(item, index)}
              </TablePrimitives.Row>
            ))}
          </TablePrimitives.Body>
        </TablePrimitives.Table>
      );
    }

    return (
      <TableVirtuoso
        computeItemKey={(_, item) => getRowKey(item, rowKey)}
        defaultItemHeight={36}
        data={effectiveData}
        context={tableContext}
        components={{
          Table: TablePrimitives.Table<T>,
          TableHead: TablePrimitives.Header,
          TableRow: TablePrimitives.Row<T>,
          TableBody: TablePrimitives.Body,
        }}
        customScrollParent={tableBodyScrollElement || undefined}
        itemContent={(index, item) => getRowContent(item, index)}
      />
    );
  };

  const ScrollContainer = virtualize ? ScrollableFlexItem : FlexItem;
  return (
    <TablePrimitives.Root className={className}>
      <Flex vertical width="100%" height="100%">
        <FlexItem grow={1}>
          <Flex vertical gap={tokens.spacing.x1} width="100%" height="100%">
            <FlexItem
              shrink={0}
              ref={tableHeaderScrollRef}
              className={styles.tableHeaderContainer}
              style={{ paddingRight: scrollbarWidth > 0 ? `${scrollbarWidth}px` : undefined }}
            >
              <TablePrimitives.Table layout={layout} context={tableContext}>
                <TablePrimitives.Header>{renderTableHeaders()}</TablePrimitives.Header>
              </TablePrimitives.Table>
            </FlexItem>
            <ScrollContainer
              className={styles.tableBodyContainer}
              ref={(ref) => {
                tableBodyScrollRef.current = ref;
                setTableBodyScrollElement(ref);
              }}
            >
              {effectiveData.length ? renderTableBody() : <Centered>{emptyContent}</Centered>}
            </ScrollContainer>
          </Flex>
        </FlexItem>
        {pagination instanceof Function ? (
          <FlexItem className={styles.paginationContainer}>{pagination(paginationProps)}</FlexItem>
        ) : (
          pagination && <FlexItem className={styles.paginationContainer}>{pagination}</FlexItem>
        )}
      </Flex>
    </TablePrimitives.Root>
  );
};

export const Table = memo(TableInner) as typeof TableInner;
