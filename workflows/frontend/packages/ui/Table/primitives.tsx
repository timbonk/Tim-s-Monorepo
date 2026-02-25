import React, { ComponentPropsWithoutRef, CSSProperties, ElementRef, forwardRef } from 'react';

import { classNames } from '@/packages/styles/classNames';

import { parseJustifyValue } from './constants';
import * as styles from './Table.css';
import { ExpandedContent, ExpandedRowItem, LoaderRow, TableContext } from './types';

type TableRootElement = ElementRef<'div'>;
interface TableRootProps extends Omit<ComponentPropsWithoutRef<'div'>, 'style'> {}

const TableRoot = forwardRef<TableRootElement, TableRootProps>((props, forwardedRef) => {
  const { className, children, ...rootProps } = props;

  return (
    <div
      ref={forwardedRef}
      className={classNames(styles.tableRoot, className)}
      data-slot="root"
      {...rootProps}
    >
      {children}
    </div>
  );
});
TableRoot.displayName = 'Table.Root';

type TableElement = ElementRef<'table'>;
interface TableTableProps<T extends object> extends Omit<
  ComponentPropsWithoutRef<'table'>,
  'style'
> {
  layout?: 'auto' | 'fixed';
  context: TableContext<T>;
}

const TableTableInner = <T extends object>(
  props: TableTableProps<T>,
  forwardedRef: React.Ref<TableElement>,
) => {
  const { className, children, layout = 'auto', context, ...tableProps } = props;
  const { enableSelection, enableRowExpansion, columns } = context;

  return (
    <table
      ref={forwardedRef}
      className={classNames(styles.table, className)}
      style={{ tableLayout: layout }}
      data-slot="table"
      {...tableProps}
    >
      <colgroup>
        {enableSelection ? (
          <col
            key="selection-column"
            style={{ width: '30px' /* 14px for checkbox, 16px for padding*/ }}
          />
        ) : null}
        {enableRowExpansion ? (
          <col
            key="expand-column"
            style={{
              width: enableSelection
                ? '34px'
                : '46px' /* 30px for button, 4px for margin, 16px for padding*/,
            }}
          />
        ) : null}
        {columns?.map((column) => (
          <col
            key={String(column.dataKey)}
            style={column.width ? { width: column.width } : undefined}
          />
        ))}
      </colgroup>
      {children}
    </table>
  );
};

const TableTable = forwardRef(TableTableInner) as {
  displayName: string;
  <T extends object>(
    props: TableTableProps<T> & { ref?: React.LegacyRef<TableElement> },
  ): React.ReactElement | null;
};
TableTable.displayName = 'Table.Table';

type TableHeaderElement = ElementRef<'thead'>;
interface TableHeaderProps extends ComponentPropsWithoutRef<'thead'> {}
const TableHeader = forwardRef<TableHeaderElement, TableHeaderProps>(
  ({ className, ...props }, forwardedRef) => (
    <thead {...props} ref={forwardedRef} className={classNames(className)} data-slot="header" />
  ),
);
TableHeader.displayName = 'Table.Header';

type TableBodyElement = ElementRef<'tbody'>;
type TableBodyProps = ComponentPropsWithoutRef<'tbody'>;

const TableBody = forwardRef<TableBodyElement, TableBodyProps>(
  ({ className, ...restProps }, ref) => (
    <tbody {...restProps} ref={ref} className={classNames(className)} data-slot="body" />
  ),
);
TableBody.displayName = 'Table.Body';

type TableRowElement = ElementRef<'tr'>;
interface TableRowProps<T extends object> extends ComponentPropsWithoutRef<'tr'> {
  context: TableContext<T>;
  ['data-index']?: number;
  item?: ExpandedRowItem<T>;
}

const TableRowInner = <T extends object>(
  props: TableRowProps<T>,
  forwardedRef: React.Ref<TableRowElement>,
) => {
  const { className, context, item, ...rowProps } = props;
  const { onRowClick } = context;
  const canClick =
    onRowClick &&
    item &&
    !(item as ExpandedContent)?.isExpandedContent &&
    !(item as LoaderRow).isLoaderRow;

  return (
    <tr
      {...rowProps}
      ref={forwardedRef}
      className={classNames(className, canClick ? styles.tableClickableRow : undefined)}
      onClick={canClick ? () => onRowClick(item as T) : undefined}
      data-slot="row"
    />
  );
};

const TableRow = forwardRef(TableRowInner) as {
  displayName: string;
  <T extends object>(
    props: TableRowProps<T> & { ref?: React.LegacyRef<TableRowElement> },
  ): React.ReactElement | null;
};
TableRow.displayName = 'Table.Row';

type TableCellElement = ElementRef<'td'>;
interface TableCellProps extends ComponentPropsWithoutRef<'td'> {
  justify?: 'start' | 'center' | 'end';
}
const TableCell = forwardRef<TableCellElement, TableCellProps>((props, forwardedRef) => {
  const { className, justify, ...cellProps } = props;
  const textAlign = justify
    ? (parseJustifyValue(justify) as CSSProperties['textAlign'])
    : undefined;

  return (
    <td
      className={classNames(styles.tableCell, className)}
      ref={forwardedRef}
      style={{ textAlign }}
      data-slot="cell"
      {...cellProps}
    />
  );
});
TableCell.displayName = 'Table.Cell';

type TableHeaderCellElement = ElementRef<'th'>;
interface TableHeaderCellProps extends ComponentPropsWithoutRef<'th'> {
  justify?: 'start' | 'center' | 'end';
}
const TableHeaderCell = forwardRef<TableHeaderCellElement, TableHeaderCellProps>(
  (props, forwardedRef) => {
    const { className, justify, ...cellProps } = props;
    const textAlign = justify
      ? (parseJustifyValue(justify) as CSSProperties['textAlign'])
      : undefined;

    return (
      <th
        className={classNames(styles.tableCell, styles.tableHeaderCell, className)}
        scope="col"
        ref={forwardedRef}
        style={{ textAlign }}
        data-slot="header-cell"
        {...cellProps}
      />
    );
  },
);
TableHeaderCell.displayName = 'Table.HeaderCell';

const Root = TableRoot;
const Table = TableTable;
const Header = TableHeader;
const Body = TableBody;
const Row = TableRow;
const Cell = TableCell;
const HeaderCell = TableHeaderCell;
export { Body, Cell, Header, HeaderCell, Root, Row, Table };

export type {
  TableBodyElement as BodyElement,
  TableBodyProps as BodyProps,
  TableCellElement as CellElement,
  TableCellProps as CellProps,
  TableHeaderCellElement as HeaderCellElement,
  TableHeaderCellProps as HeaderCellProps,
  TableHeaderElement as HeaderElement,
  TableHeaderProps as HeaderProps,
  TableRootElement as RootElement,
  TableRootProps as RootProps,
  TableRowElement as RowElement,
  TableRowProps as RowProps,
  TableElement as TableElement,
  TableTableProps as TableProps,
};
