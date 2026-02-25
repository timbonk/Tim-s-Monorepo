import type { Meta, StoryObj } from '@storybook/react-vite';
import React from 'react';

import { tokens } from '@/packages/styles/tokens.css';

import { Code, Heading, Text } from './Text';
import { textVariants } from './Text.tokens';

const sampleText = 'The quick brown fox jumps over the lazy dog';
const shortText = 'The quick brown fox';
const codeSample = 'const value = fn(x, y)';

const meta = {
  title: 'UI/Typography',
  component: Text,
  parameters: {
    controls: { disable: true },
  },
  args: {
    children: sampleText,
    variant: 'normal',
  },
} satisfies Meta<typeof Text>;

export default meta;
type Story = StoryObj<typeof meta>;

const Section = ({ label, children }: { label: string; children: React.ReactNode }) => (
  <div style={{ marginBottom: 48 }}>
    <div
      style={{
        fontSize: 11,
        fontFamily: 'monospace',
        letterSpacing: '0.08em',
        textTransform: 'uppercase',
        color: '#888',
        borderBottom: '1px solid #e5e5e5',
        paddingBottom: 8,
        marginBottom: 24,
      }}
    >
      {label}
    </div>
    {children}
  </div>
);

const Row = ({
  label,
  labelWidth = 120,
  truncate = false,
  children,
}: {
  label: string;
  labelWidth?: number;
  truncate?: boolean;
  children: React.ReactNode;
}) => (
  <div
    style={{
      display: 'grid',
      gridTemplateColumns: `${labelWidth}px 1fr`,
      alignItems: 'baseline',
      gap: 16,
      marginBottom: 16,
      minWidth: 0,
    }}
  >
    <span
      style={{
        fontSize: 11,
        fontFamily: 'monospace',
        color: '#aaa',
        flexShrink: 0,
        paddingTop: 2,
      }}
    >
      {label}
    </span>
    <div
      style={
        truncate
          ? { overflow: 'hidden', whiteSpace: 'nowrap', textOverflow: 'ellipsis', minWidth: 0 }
          : undefined
      }
    >
      {children}
    </div>
  </div>
);

export const Overview: Story = {
  render: () => (
    <div style={{ padding: '40px 48px', maxWidth: 960 }}>
      <Section label="Heading">
        {(Object.keys(textVariants.heading) as Array<keyof typeof textVariants.heading>).map(
          (variant) => (
            <Row key={variant} label={variant} truncate>
              <Heading variant={variant}>{shortText}</Heading>
            </Row>
          ),
        )}
      </Section>

      <Section label="Text">
        {(Object.keys(textVariants.text) as Array<keyof typeof textVariants.text>).map(
          (variant) => (
            <Row key={variant} label={variant}>
              <Text variant={variant}>{sampleText}</Text>
            </Row>
          ),
        )}
      </Section>

      <Section label="Code">
        {(Object.keys(textVariants.code) as Array<keyof typeof textVariants.code>).map(
          (variant) => (
            <Row key={variant} label={variant}>
              <Code variant={variant}>{codeSample}</Code>
            </Row>
          ),
        )}
      </Section>
    </div>
  ),
};

const tones: Array<{ label: string; tone: string | undefined; note?: string }> = [
  { label: 'tokens.colors.gray12', tone: tokens.colors.gray12, note: 'default body text' },
  { label: 'tokens.colors.gray11', tone: tokens.colors.gray11, note: 'secondary / muted' },
  { label: 'tokens.colors.gray10', tone: tokens.colors.gray10, note: 'placeholder / disabled' },
  { label: 'tokens.colors.brand9', tone: tokens.colors.brand9, note: 'brand accent' },
  { label: 'tokens.colors.error9', tone: tokens.colors.error9, note: 'danger / destructive' },
  { label: 'tokens.colors.success9', tone: tokens.colors.success9, note: 'success / positive' },
  { label: 'tokens.colors.warning9', tone: tokens.colors.warning9, note: 'warning / caution' },
  { label: 'tokens.colors.info9', tone: tokens.colors.info9, note: 'informational' },
  { label: "'inherit'", tone: 'inherit', note: 'inherits from parent' },
];

export const Tones: Story = {
  render: () => (
    <div style={{ padding: '40px 48px', maxWidth: 960 }}>
      <Section label="Tone — Text.normal">
        {tones.map(({ label, tone, note }) => (
          <Row key={label} label={label} labelWidth={220}>
            <Text tone={tone as never}>
              {sampleText}
              {note && (
                <span
                  style={{ marginLeft: 12, fontSize: 11, fontFamily: 'monospace', color: '#bbb' }}
                >
                  — {note}
                </span>
              )}
            </Text>
          </Row>
        ))}
      </Section>
    </div>
  ),
};
