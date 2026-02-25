import { useEffect, useMemo, useState } from 'react';

import { TableProps } from '../types';

export const useTablePagination = <T extends object>({
  data,
  pagination,
}: Pick<TableProps<T>, 'data' | 'pagination'>) => {
  const [rowsPerPage, setRowsPerPage] = useState<number>();
  const [pageNumber, setPageNumber] = useState(1);

  useEffect(() => {
    if (rowsPerPage != null) {
      setPageNumber(1);
    }
  }, [data, rowsPerPage]);

  const hasPagination = !!pagination;
  const pageData = useMemo(() => {
    if (!rowsPerPage || !hasPagination) return data;
    return data.slice((pageNumber - 1) * rowsPerPage, pageNumber * rowsPerPage);
  }, [data, pageNumber, rowsPerPage, hasPagination]);

  return {
    pageData,
    currentPage: pageNumber,
    onPageChange: setPageNumber,
    onRowsPerPageChange: setRowsPerPage,
    totalRows: data.length,
    isTableConnect: true,
  };
};
