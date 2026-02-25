import { useMemo } from 'react';

import { useComputedState, usePersistentCallback } from '@/packages/utils';

import { ALL_ROWS_EXPANDED, ExpandedRowItem, TableProps } from '../types';
import { getRowKey, isCurrentKeyIncluded, isEmptyTableState } from '../utils';

export const useTableExpansion = <T extends object>({
  data,
  enableRowExpansion,
  expandedRowKeys,
  onRowExpansionChange,
  getExpandedRowContent,
  rowKey,
}: Pick<
  TableProps<T>,
  | 'data'
  | 'enableRowExpansion'
  | 'expandedRowKeys'
  | 'onRowExpansionChange'
  | 'getExpandedRowContent'
  | 'rowKey'
>) => {
  const [expandedRows, setExpandedRows] = useComputedState(
    () => (expandedRowKeys === ALL_ROWS_EXPANDED ? expandedRowKeys : new Set(expandedRowKeys)),
    [expandedRowKeys],
  );

  const dataWithExpandedRows = useMemo(() => {
    if (!enableRowExpansion || isEmptyTableState(expandedRows))
      return data as (T & { __isExpanded?: boolean })[];

    return data.flatMap((row) => {
      const currentRowKey = getRowKey(row, rowKey);
      if (isCurrentKeyIncluded(currentRowKey, expandedRows)) {
        return [
          { ...row, __isExpanded: true },
          {
            key: `${currentRowKey}-expanded`,
            isExpandedContent: true,
            content: getExpandedRowContent?.(row),
          },
        ];
      }
      return { ...row, __isExpanded: false };
    });
  }, [data, enableRowExpansion, expandedRows, getExpandedRowContent, rowKey]);

  const toggleRowExpansion = usePersistentCallback((row: T, expanded: boolean) => {
    const currentRowKey = getRowKey(row, rowKey);
    const nextState =
      expandedRows === ALL_ROWS_EXPANDED
        ? new Set(data.map((row) => getRowKey(row, rowKey)))
        : new Set(expandedRows);

    if (expanded) {
      nextState.add(currentRowKey);
    } else {
      nextState.delete(currentRowKey);
    }

    if (onRowExpansionChange) {
      onRowExpansionChange(Array.from(nextState));
    } else {
      setExpandedRows(nextState);
    }
  });

  const toggleAllRowsExpansion = usePersistentCallback((expanded: boolean) => {
    if (onRowExpansionChange) {
      onRowExpansionChange(expanded ? ALL_ROWS_EXPANDED : []);
    } else {
      setExpandedRows(expanded ? ALL_ROWS_EXPANDED : new Set());
    }
  });

  return {
    hasExpandedRows: !isEmptyTableState(expandedRows),
    dataWithExpandedRows: dataWithExpandedRows as ExpandedRowItem<T>[],
    toggleRowExpansion,
    toggleAllRowsExpansion,
  };
};
