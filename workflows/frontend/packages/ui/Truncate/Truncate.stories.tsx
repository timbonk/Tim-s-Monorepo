import type { Meta, StoryObj } from '@storybook/react-vite';
import React from 'react';

import { Truncate } from './Truncate';

const longText =
  'This is a very long value that should truncate when the container width is not large enough.';
const shortText = 'This is a very short text.';

const meta = {
  title: 'UI/Truncate',
  component: Truncate,
  parameters: {
    controls: { disable: true },
  },
  args: {
    children: longText,
  },
} satisfies Meta<typeof Truncate>;

export default meta;
type Story = StoryObj<typeof meta>;

const Frame = ({ children }: { children: React.ReactNode }) => (
  <div style={{ width: 220, border: '1px solid #ddd', borderRadius: 8, padding: 8 }}>
    {children}
  </div>
);

const Section = ({ label, children }: { label: string; children: React.ReactNode }) => (
  <div style={{ marginBottom: 32 }}>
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

export const Overview: Story = {
  render: () => (
    <div style={{ padding: '40px 48px' }}>
      <Section label="Default — tooltip on truncation">
        <Frame>
          <Truncate showTooltip>{longText}</Truncate>
        </Frame>
      </Section>

      <Section label="No tooltip">
        <Frame>
          <Truncate showTooltip={false}>{longText}</Truncate>
        </Frame>
      </Section>

      <Section label="Short text — no truncation, no tooltip">
        <Frame>
          <Truncate showTooltip>{shortText}</Truncate>
        </Frame>
      </Section>

      <Section label="Always show tooltip — even when not truncated">
        <Frame>
          <Truncate alwaysShowTooltip>{shortText}</Truncate>
        </Frame>
      </Section>

      <Section label="Custom tooltip label + truncated content">
        <Frame>
          <Truncate showTooltip tooltip="Full value">
            {longText}
          </Truncate>
        </Frame>
      </Section>
    </div>
  ),
};
