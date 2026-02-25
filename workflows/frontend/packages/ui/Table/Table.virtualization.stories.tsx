import type { Meta, StoryObj } from '@storybook/react-vite';
import React from 'react';

import { Pagination } from '../Pagination';
import { Table } from './Table';
import sourceRows from './Table.stories.json';
import type { TableColumn } from './types';

type SourceRow = {
  id: string;
  email?: string;
  username?: string;
  apiKey?: string;
  createdAt?: string;
  updatedAt?: string;
  description?: string;
  content?: string;
  roles?: string[];
  profile?: {
    name?: string;
    company?: string;
    dob?: string;
    address?: string;
    location?: { lat?: number; long?: number };
  };
};

type VRow = Record<string, string>;

const rawRows = sourceRows as SourceRow[];

const toVRow = (row: SourceRow, index: number): VRow => {
  const email = row.email ?? '';
  const username = row.username ?? '';
  const description = row.description ?? '';
  const content = row.content ?? '';

  return {
    id: row.id ?? '',
    email,
    username,
    apiKey: row.apiKey ?? '',
    createdAt: row.createdAt ?? '',
    updatedAt: row.updatedAt ?? '',
    name: row.profile?.name ?? '',
    company: row.profile?.company ?? '',
    dob: row.profile?.dob ?? '',
    address: row.profile?.address ?? '',
    lat: String(row.profile?.location?.lat ?? ''),
    long: String(row.profile?.location?.long ?? ''),
    rolePrimary: row.roles?.[0] ?? '',
    description,
    content,
    emailDomain: email.includes('@') ? email.split('@')[1] : '',
    usernamePrefix: username.slice(0, 4),
    descriptionLength: String(description.length),
    contentLength: String(content.length),
    rowIndex: String(index + 1),
  };
};

const vRows: VRow[] = rawRows.map(toVRow);
const columnKeys = Object.keys(vRows[0] || {});

const allColumns: TableColumn<VRow>[] = columnKeys.map((key, index) => ({
  dataKey: key,
  title: key.replace(/([A-Z])/g, ' $1').toUpperCase(),
  align: key.includes('Length') || key === 'rowIndex' ? 'end' : 'start',
  sortable: index % 2 === 0,
  width: '180px',
}));

const fewColumns = allColumns.slice(0, 4);

const selectedRowKeys = ['6993dc4b53a29d7f586efa1b', '6993dc4ba4a9fa3d7206e62a'];
const expandedRowKeys = ['6993dc4b53a29d7f586efa1b', '6993dc4ba4a9fa3d7206e62a'];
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

const Frame = ({ children, height = 360 }: { children: React.ReactNode; height?: number }) => (
  <div style={{ height, width: '100%' }}>{children}</div>
);

const meta = {
  title: 'UI/Table/Virtualization',
  component: Table,
  parameters: {
    controls: { disable: true },
    layout: 'padded',
  },
} satisfies Meta<typeof Table>;

export default meta;
type Story = StoryObj;

export const Scroll: Story = {
  render: () => (
    <div style={{ padding: '40px 48px' }}>
      <Section label="Horizontal scroll">
        <div style={{ width: 960 }}>
          <Frame>
            <Table<VRow> data={vRows} rowKey="id" columns={allColumns} layout="fixed" virtualize />
          </Frame>
        </div>
      </Section>

      <Section label="Vertical scroll">
        <Frame height={320}>
          <Table<VRow> data={vRows} rowKey="id" columns={fewColumns} layout="fixed" virtualize />
        </Frame>
      </Section>
    </div>
  ),
};

export const States: Story = {
  render: () => (
    <div style={{ padding: '40px 48px' }}>
      <Section label="Empty">
        <Frame height={320}>
          <Table<VRow>
            data={[]}
            rowKey="id"
            columns={allColumns}
            layout="fixed"
            emptyContent={<div style={{ padding: 16, textAlign: 'center' }}>No data</div>}
            virtualize
          />
        </Frame>
      </Section>

      <Section label="Loading">
        <Frame height={320}>
          <Table<VRow>
            data={[]}
            rowKey="id"
            columns={allColumns}
            layout="fixed"
            loading
            virtualize
            enableRowExpansion
            enableSelection
          />
        </Frame>
      </Section>
    </div>
  ),
};

export const RowFeatures: Story = {
  render: () => (
    <div style={{ padding: '40px 48px' }}>
      <Section label="Selection">
        <Frame height={320}>
          <Table<VRow>
            data={vRows}
            rowKey="id"
            columns={allColumns}
            layout="fixed"
            enableSelection
            onSelectionChange={console.log}
            selectedRowKeys={selectedRowKeys}
            virtualize
          />
        </Frame>
      </Section>

      <Section label="Expandable rows">
        <Frame height={320}>
          <Table<VRow>
            data={vRows}
            rowKey="id"
            columns={allColumns}
            layout="fixed"
            enableRowExpansion
            onRowExpansionChange={console.log}
            expandedRowKeys={expandedRowKeys}
            getExpandedRowContent={expandedContent}
            virtualize
          />
        </Frame>
      </Section>

      <Section label="Selection + expandable">
        <Frame height={320}>
          <Table<VRow>
            data={vRows}
            rowKey="id"
            columns={allColumns}
            layout="fixed"
            enableSelection
            enableRowExpansion
            onSelectionChange={console.log}
            selectedRowKeys={selectedRowKeys}
            onRowExpansionChange={console.log}
            expandedRowKeys={expandedRowKeys}
            getExpandedRowContent={expandedContent}
            virtualize
          />
        </Frame>
      </Section>
    </div>
  ),
};

export const WithPagination: Story = {
  render: () => (
    <Frame height={320}>
      <Table<VRow>
        data={vRows}
        rowKey="id"
        columns={allColumns}
        layout="fixed"
        virtualize
        pagination={(paginationProps) => (
          <Pagination rowsPerPage={100} variant="full" mode="text" {...paginationProps} />
        )}
      />
    </Frame>
  ),
};
