import React from 'react';

import { tokens } from '@/packages/styles/tokens.css';
import { useBoundState, useOnMount } from '@/packages/utils';

import type { ButtonProps } from '../Button';
import { FlexItem } from '../Layout';
import { Box } from '../Layout/Box';
import * as PaginationPrimitives from './primitives';

export type PaginationProps = {
  currentPage: number;
  totalRows: number;
  rowsPerPage: number;
  onPageChange?: (page: number) => void;
  onRowsPerPageChange?: (rowsPerPage: number) => void;
  hideCount?: boolean;
  variant?: 'simple' | 'full';
  mode?: 'icons' | 'text';
  buttonVariant?: ButtonProps['variant'];
  size?: ButtonProps['size'];
  entityName?: string;
  isTableConnect?: boolean;
};

const formatCount = (n: number) => new Intl.NumberFormat('en-US').format(Math.round(n));

export const Pagination = ({
  currentPage,
  totalRows,
  rowsPerPage: _rowsPerPage,
  onPageChange,
  onRowsPerPageChange,
  hideCount,
  variant,
  buttonVariant,
  entityName = 'item',
  isTableConnect,
  ...restProps
}: PaginationProps) => {
  const rowsPerPage = Math.max(_rowsPerPage, 1);
  const [pageNumber, setPageNumber] = useBoundState(currentPage, onPageChange);

  useOnMount(() => {
    if (isTableConnect) {
      onPageChange?.(pageNumber);
      onRowsPerPageChange?.(rowsPerPage);
    }
  });

  const hasCount = totalRows > 0;
  const startIndex = (pageNumber - 1) * rowsPerPage + 1;
  const endIndex = Math.min(pageNumber * rowsPerPage, totalRows);
  const totalPages = Math.ceil(totalRows / rowsPerPage);

  return (
    <PaginationPrimitives.Nav align={hasCount ? 'between' : 'center'}>
      <FlexItem>
        {hasCount &&
          (hideCount ? (
            <div />
          ) : (
            <span className={'whitespace-nowrap'}>
              Viewing {formatCount(startIndex)} - {formatCount(endIndex)} of{' '}
              {formatCount(totalRows)} {entityName}
              {totalRows > 1 ? 's' : ''}
            </span>
          ))}
      </FlexItem>

      <FlexItem>
        <PaginationPrimitives.Content gap={tokens.spacing.x7}>
          {variant === 'full' && (
            <PaginationPrimitives.First
              {...restProps}
              variant={buttonVariant}
              onClick={() => setPageNumber(1)}
              disabled={pageNumber === 1}
            />
          )}
          <PaginationPrimitives.Previous
            {...restProps}
            variant={buttonVariant}
            onClick={() => setPageNumber(pageNumber - 1)}
            disabled={pageNumber === 1}
          />
          {variant === 'full' && (
            <PaginationPrimitives.Item aria-current="page">
              <Box padding={tokens.spacing.x6}>{pageNumber}</Box>
            </PaginationPrimitives.Item>
          )}
          <PaginationPrimitives.Next
            {...restProps}
            variant={buttonVariant}
            onClick={() => setPageNumber(pageNumber + 1)}
            disabled={pageNumber >= totalPages}
          />
          {variant === 'full' && (
            <PaginationPrimitives.Last
              {...restProps}
              variant={buttonVariant}
              onClick={() => setPageNumber(totalPages)}
              disabled={pageNumber >= totalPages}
            />
          )}
        </PaginationPrimitives.Content>
      </FlexItem>
    </PaginationPrimitives.Nav>
  );
};
