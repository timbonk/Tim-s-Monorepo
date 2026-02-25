import React from 'react';

type TableRowsLoaderProps = {
  colSpan?: number;
  containerHeight?: number;
  rowHeight?: number;
  isHeaderLoader?: boolean;
};

export const TableRowsLoader = ({
  colSpan = 100,
  containerHeight = 400,
  rowHeight = 50,
  isHeaderLoader = false,
}: TableRowsLoaderProps) => {
  const numberOfRows = Math.ceil(containerHeight / rowHeight) + 1;

  return (
    <tbody>
      {isHeaderLoader && (
        <tr key={`header-loader-row`}>
          <td colSpan={colSpan}>
            <div className="h-10 w-full bg-background-secondary rounded animate-pulse" />
          </td>
        </tr>
      )}
      {Array.from({ length: numberOfRows }).map((_, rowIndex) => (
        <tr key={`loader-row-${rowIndex}`}>
          <td colSpan={colSpan}>
            <div className="h-14 w-full bg-skeleton rounded animate-pulse" />
          </td>
        </tr>
      ))}
    </tbody>
  );
};
