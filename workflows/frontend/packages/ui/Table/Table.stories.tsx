import type { Meta, StoryObj } from '@storybook/react-vite';
import React from 'react';

import { Pagination as PaginationComponent } from '../Pagination';
import { Table } from './Table';
import type { TableColumn } from './types';

type Row = {
  id: string;
  name: string;
  owner: string;
  status: 'Open' | 'In Progress' | 'Done';
  updatedAt: string;
};

const rows: Row[] = [
  {
    id: '1',
    name: 'Redesign metrics page',
    owner: 'Avery',
    status: 'In Progress',
    updatedAt: '2026-02-14',
  },
  { id: '2', name: 'Add Storybook stories', owner: 'Sam', status: 'Open', updatedAt: '2026-02-16' },
  {
    id: '3',
    name: 'QA handoff checklist',
    owner: 'Jordan',
    status: 'Done',
    updatedAt: '2026-02-12',
  },
  {
    id: '4',
    name: 'Refine onboarding flow',
    owner: 'Kai',
    status: 'Open',
    updatedAt: '2026-02-11',
  },
];

const columns: TableColumn<Row>[] = [
  { dataKey: 'name', title: 'Task', sortable: true, width: '40%' },
  { dataKey: 'owner', title: 'Owner', sortable: true, width: '20%' },
  { dataKey: 'status', title: 'Status', align: 'center', sortable: true, width: '20%' },
  { dataKey: 'updatedAt', title: 'Updated', align: 'end', sortable: true, width: '20%' },
];

const selectedRowKeys = ['1', '2'];
const expandedRowKeys = ['1', '2'];
const expandedContent = () => (
  <div style={{ height: 80, padding: 16, textAlign: 'center' }}>Expanded content</div>
);

const Section = ({ label, children }: { label: string; children: React.ReactNode }) => (
  <div style={{ marginBottom: 40 }}>
    <div
      style={{
        fontSize: 11,
        fontFamily: 'monospace',
        letterSpacing: '0.08em',
        textTransform: 'uppercase',
        color: '#888',
        borderBottom: '1px solid #e5e5e5',
        paddingBottom: 8,
        marginBottom: 16,
      }}
    >
      {label}
    </div>
    {children}
  </div>
);

const meta = {
  title: 'UI/Table',
  component: Table,
  parameters: {
    controls: { disable: true },
    layout: 'padded',
  },
} satisfies Meta<typeof Table>;

export default meta;
type Story = StoryObj;

export const Default: Story = {
  render: () => (
    <div style={{ width: '100%', padding: 8 }}>
      <Table<Row>
        data={rows}
        rowKey="id"
        columns={columns}
        layout="fixed"
        stickyHeader={false}
        virtualize={false}
      />
    </div>
  ),
};

export const States: Story = {
  render: () => (
    <div style={{ padding: '40px 48px' }}>
      <Section label="Empty">
        <Table<Row>
          data={[]}
          rowKey="id"
          columns={columns}
          layout="fixed"
          emptyContent={<div style={{ padding: 16, textAlign: 'center' }}>No data</div>}
          virtualize={false}
        />
      </Section>

      <Section label="Loading">
        <Table<Row>
          data={[]}
          rowKey="id"
          columns={columns}
          layout="fixed"
          loading
          virtualize={false}
        />
      </Section>
    </div>
  ),
};

export const RowFeatures: Story = {
  render: () => (
    <div style={{ padding: '40px 48px' }}>
      <Section label="Selection">
        <Table<Row>
          data={rows}
          rowKey="id"
          columns={columns}
          layout="fixed"
          enableSelection
          onSelectionChange={console.log}
          selectedRowKeys={selectedRowKeys}
          virtualize={false}
        />
      </Section>

      <Section label="Expandable rows">
        <Table<Row>
          data={rows}
          rowKey="id"
          columns={columns}
          layout="fixed"
          enableRowExpansion
          onRowExpansionChange={console.log}
          expandedRowKeys={expandedRowKeys}
          getExpandedRowContent={expandedContent}
          virtualize={false}
        />
      </Section>

      <Section label="Selection + expandable">
        <Table<Row>
          data={rows}
          rowKey="id"
          columns={columns}
          layout="fixed"
          enableSelection
          enableRowExpansion
          onSelectionChange={console.log}
          selectedRowKeys={selectedRowKeys}
          onRowExpansionChange={console.log}
          expandedRowKeys={expandedRowKeys}
          getExpandedRowContent={expandedContent}
          virtualize={false}
        />
      </Section>
    </div>
  ),
};

const paginationBase = {
  currentPage: 5,
  rowsPerPage: 10,
  totalRows: 100,
  onPageChange: () => {},
  onRowsPerPageChange: () => {},
};

export const Pagination: Story = {
  render: () => (
    <div style={{ padding: '40px 48px' }}>
      <Section label="Simple — icons">
        <Table<Row>
          data={rows}
          rowKey="id"
          columns={columns}
          layout="fixed"
          virtualize={false}
          pagination={<PaginationComponent {...paginationBase} variant="simple" />}
        />
      </Section>

      <Section label="Simple — text">
        <Table<Row>
          data={rows}
          rowKey="id"
          columns={columns}
          layout="fixed"
          virtualize={false}
          pagination={<PaginationComponent {...paginationBase} variant="simple" mode="text" />}
        />
      </Section>

      <Section label="Full — icons">
        <Table<Row>
          data={rows}
          rowKey="id"
          columns={columns}
          layout="fixed"
          virtualize={false}
          pagination={<PaginationComponent {...paginationBase} variant="full" />}
        />
      </Section>

      <Section label="Full — text">
        <Table<Row>
          data={rows}
          rowKey="id"
          columns={columns}
          layout="fixed"
          virtualize={false}
          pagination={<PaginationComponent {...paginationBase} variant="full" mode="text" />}
        />
      </Section>
    </div>
  ),
};
