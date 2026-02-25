import { get, set } from 'lodash-es';
import { useMemo } from 'react';

import { anySort, SortDirection, useBoundState, usePersistentCallback } from '@/packages/utils';

import { TableColumn, TableProps } from '../types';

export const useOfflineTableSort = <T extends object>({
  data,
  columns,
  sortField,
  sortDirection,
  allowOfflineSort,
}: Pick<TableProps<T>, 'data' | 'columns'> & {
  allowOfflineSort: boolean;
  sortField?: keyof T;
  sortDirection?: SortDirection;
}) => {
  const columnMap = useMemo(() => {
    if (!allowOfflineSort) return {} as Record<keyof T, TableColumn<T>>;

    return columns.reduce(
      (acc, column) => {
        acc[column.dataKey] = column;
        return acc;
      },
      {} as Record<keyof T, TableColumn<T>>,
    );
  }, [columns, allowOfflineSort]);

  const sortedData = useMemo(() => {
    if (!sortField || !allowOfflineSort) return data;

    const updatedData = data.map((item) => {
      const updatedItem = structuredClone(item);
      const value = get(item, sortField);
      set(
        updatedItem,
        '__computedValue',
        columnMap[sortField]?.computedValue?.(value, item) ?? value,
      );
      return updatedItem;
    });

    return updatedData.sort((a, b) => {
      const aValue = get(a, '__computedValue');
      const bValue = get(b, '__computedValue');
      return anySort(aValue, bValue, sortDirection, columnMap[sortField]?.sortFn);
    });
  }, [data, sortField, sortDirection, columnMap, allowOfflineSort]);

  return { sortedData };
};

export const useTableSort = <T extends object>({
  data,
  columns,
  sortField: _sortField,
  sortDirection: _sortDirection,
  onSort,
}: Pick<TableProps<T>, 'data' | 'columns' | 'sortField' | 'sortDirection' | 'onSort'>) => {
  const shouldUseOfflineSort = useMemo(() => !onSort, [onSort]);
  const [sortField, setSortField] = useBoundState(_sortField);
  const [sortDirection, setSortDirection] = useBoundState(_sortDirection);

  const { sortedData } = useOfflineTableSort({
    data,
    columns,
    sortField,
    sortDirection,
    allowOfflineSort: shouldUseOfflineSort,
  });

  const handleSort = usePersistentCallback((sortField: keyof T, sortDirection: SortDirection) => {
    if (shouldUseOfflineSort) {
      setSortField(sortField);
      setSortDirection(sortDirection);
    } else {
      onSort?.(sortField, sortDirection);
    }
  });

  return {
    sortField,
    sortDirection,
    handleSort,
    sortedData,
  };
};
