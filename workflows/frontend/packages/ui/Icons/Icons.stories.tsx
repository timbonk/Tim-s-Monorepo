import type { Meta, StoryObj } from '@storybook/react-vite';
import React from 'react';

import {
  IconArrowDownOutline12,
  IconArrowUpOutline12,
  IconCheckOutline12,
  IconChevronDownOutline12,
  IconChevronExpandYOutline12,
  IconChevronLeftOutline12,
  IconChevronRightOutline12,
  IconChevronUpOutline12,
  IconCircularLoaderFill24,
  IconDoubleChevronLeftOutline12,
  IconDoubleChevronRightOutline12,
  IconMinusOutline12,
  type NucleoIconProps,
} from './Icons';

const meta = {
  title: 'UI/Icons',
  tags: ['autodocs'],
} satisfies Meta;

export default meta;

type Story = StoryObj;

const icons: { name: string; Component: React.FC<NucleoIconProps> }[] = [
  { name: 'IconArrowDownOutline12', Component: IconArrowDownOutline12 },
  { name: 'IconArrowUpOutline12', Component: IconArrowUpOutline12 },
  { name: 'IconCheckOutline12', Component: IconCheckOutline12 },
  { name: 'IconChevronDownOutline12', Component: IconChevronDownOutline12 },
  { name: 'IconChevronExpandYOutline12', Component: IconChevronExpandYOutline12 },
  { name: 'IconChevronLeftOutline12', Component: IconChevronLeftOutline12 },
  { name: 'IconChevronRightOutline12', Component: IconChevronRightOutline12 },
  { name: 'IconChevronUpOutline12', Component: IconChevronUpOutline12 },
  { name: 'IconMinusOutline12', Component: IconMinusOutline12 },
  { name: 'IconDoubleChevronLeftOutline12', Component: IconDoubleChevronLeftOutline12 },
  { name: 'IconDoubleChevronRightOutline12', Component: IconDoubleChevronRightOutline12 },
  { name: 'IconCircularLoaderFill24', Component: IconCircularLoaderFill24 },
];

export const AllIcons: Story = {
  render: () => (
    <div
      style={{
        display: 'grid',
        gridTemplateColumns: 'repeat(3, 1fr)',
        gap: '8px',
        padding: '24px',
      }}
    >
      {icons.map(({ name, Component }) => (
        <div
          key={name}
          style={{
            display: 'flex',
            alignItems: 'center',
            gap: '12px',
            padding: '8px 12px',
            border: '1px solid #e5e7eb',
            borderRadius: '6px',
            background: '#fff',
          }}
        >
          <Component />
          <span style={{ fontSize: '12px', color: '#374151', flex: 1, whiteSpace: 'nowrap' }}>
            {name}
          </span>
          <button
            onClick={() => navigator.clipboard.writeText(name)}
            title="Copy name"
            style={{
              padding: '2px 8px',
              fontSize: '11px',
              color: '#6b7280',
              background: '#f3f4f6',
              border: '1px solid #e5e7eb',
              borderRadius: '4px',
              cursor: 'pointer',
              flexShrink: 0,
            }}
          >
            copy
          </button>
        </div>
      ))}
    </div>
  ),
};

export const WithColor: Story = {
  render: () => (
    <div style={{ display: 'flex', gap: '16px', padding: '24px' }}>
      <IconChevronRightOutline12 color="#3b82f6" />
      <IconCheckOutline12 color="#22c55e" />
      <IconMinusOutline12 color="#ef4444" />
      <IconCircularLoaderFill24 color="#8b5cf6" />
    </div>
  ),
};

export const Sizes: Story = {
  render: () => (
    <div style={{ display: 'flex', alignItems: 'center', gap: '16px', padding: '24px' }}>
      <IconChevronRightOutline12 size={8} />
      <IconChevronRightOutline12 size={12} />
      <IconChevronRightOutline12 size={16} />
      <IconChevronRightOutline12 size={24} />
    </div>
  ),
};
