import { useComputedState, usePersistentCallback } from '@/packages/utils';

import { ALL_ROWS_SELECTED, TableProps } from '../types';
import { getRowKey } from '../utils';

export const useTableSelection = <T extends object>({
  data,
  selectedRowKeys,
  onSelectionChange,
  rowKey,
}: Pick<
  TableProps<T>,
  'data' | 'enableSelection' | 'selectedRowKeys' | 'onSelectionChange' | 'rowKey'
>) => {
  const [selectedRows, setSelectedRows] = useComputedState(
    () => (selectedRowKeys === ALL_ROWS_SELECTED ? selectedRowKeys : new Set(selectedRowKeys)),
    [selectedRowKeys],
  );

  const toggleRowSelection = usePersistentCallback((row: T, selected: boolean) => {
    const currentRowKey = getRowKey(row, rowKey);
    const nextState =
      selectedRows === ALL_ROWS_SELECTED
        ? new Set(data.map((row) => getRowKey(row, rowKey)))
        : new Set(selectedRows);

    if (selected) {
      nextState.add(currentRowKey);
    } else {
      nextState.delete(currentRowKey);
    }

    if (onSelectionChange) {
      onSelectionChange(Array.from(nextState));
    } else {
      setSelectedRows(nextState);
    }
  });

  const toggleAllRowsSelection = usePersistentCallback((selected: boolean) => {
    if (onSelectionChange) {
      onSelectionChange(selected ? ALL_ROWS_SELECTED : []);
    } else {
      setSelectedRows(selected ? ALL_ROWS_SELECTED : new Set());
    }
  });

  return {
    selectedRows: selectedRows as Set<string> | typeof ALL_ROWS_SELECTED,
    toggleRowSelection,
    toggleAllRowsSelection,
  };
};
