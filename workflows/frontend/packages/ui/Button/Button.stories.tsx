import type { Meta, StoryObj } from '@storybook/react-vite';
import React from 'react';

import { DropdownButton, PlainButton, PopoverButton } from './auxiliary';
import { Button } from './Button';
import { buttonRadiusTokens, buttonSizeTokens, buttonVariantTokens } from './Button.tokens';

const controlsInclude = [
  'children',
  'variant',
  'size',
  'radius',
  'loading',
  'disabled',
  'disableWhileLoading',
  'disableReason',
  'tooltip',
];

const baseArgs = {
  children: 'Button',
  variant: 'default',
  size: 'md',
  radius: 'default',
  loading: false,
  disabled: false,
} satisfies Meta<typeof Button>['args'];

const baseArgTypes = {
  asChild: { table: { disable: true }, control: { disable: true } },
  variant: { control: 'select', options: Object.keys(buttonVariantTokens) },
  size: { control: 'select', options: Object.keys(buttonSizeTokens) },
  radius: { control: 'inline-radio', options: Object.keys(buttonRadiusTokens) },
  disableReason: { control: 'text', table: { type: { summary: 'string' } } },
  tooltip: { control: 'text', table: { type: { summary: 'string' } } },
} as const;

const meta = {
  title: 'UI/Button',
  component: Button,
  parameters: { controls: { include: controlsInclude } },
  args: baseArgs,
  argTypes: baseArgTypes as Meta<typeof Button>['argTypes'],
} satisfies Meta<typeof Button>;

export default meta;
type Story = StoryObj<typeof meta>;

// ─── Overview ────────────────────────────────────────────────────────────────

const STATE_COLS = ['Normal', 'Disabled', 'Loading', 'Disabled Loading'] as const;
const BUTTON_TABLE_MIN_WIDTH = 668;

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

const StateHeader = () => (
  <div
    style={{
      display: 'grid',
      gridTemplateColumns: '140px repeat(4, 120px)',
      gap: 12,
      marginBottom: 8,
      minWidth: BUTTON_TABLE_MIN_WIDTH,
    }}
  >
    <span />
    {STATE_COLS.map((col) => (
      <span
        key={col}
        style={{ fontSize: 11, fontFamily: 'monospace', color: '#bbb', textAlign: 'center' }}
      >
        {col}
      </span>
    ))}
  </div>
);

const Row = ({
  label,
  variant,
  size,
  radius,
  backgroundColor,
}: {
  label: string;
  variant: keyof typeof buttonVariantTokens;
  size: keyof typeof buttonSizeTokens;
  radius: keyof typeof buttonRadiusTokens;
  backgroundColor?: string;
}) => (
  <div
    style={{
      width: '100%',
      minWidth: BUTTON_TABLE_MIN_WIDTH,
      backgroundColor,
      marginBottom: 10,
      padding: backgroundColor ? '8px 0' : undefined,
    }}
  >
    <div
      style={{
        display: 'grid',
        gridTemplateColumns: '140px repeat(4, 120px)',
        gap: 12,
        alignItems: 'center',
      }}
    >
      <span style={{ fontSize: 11, fontFamily: 'monospace', color: '#aaa' }}>{label}</span>
      <div style={{ display: 'flex', justifyContent: 'center' }}>
        <Button variant={variant} size={size} radius={radius}>
          Button
        </Button>
      </div>
      <div style={{ display: 'flex', justifyContent: 'center' }}>
        <Button variant={variant} size={size} radius={radius} disabled>
          Button
        </Button>
      </div>
      <div style={{ display: 'flex', justifyContent: 'center' }}>
        <Button variant={variant} size={size} radius={radius} loading>
          Button
        </Button>
      </div>
      <div style={{ display: 'flex', justifyContent: 'center' }}>
        <Button variant={variant} size={size} radius={radius} loading disabled>
          Button
        </Button>
      </div>
    </div>
  </div>
);

export const Overview: Story = {
  parameters: { controls: { disable: true } },
  render: () => (
    <div style={{ padding: '40px 48px', overflowX: 'auto' }}>
      <div style={{ minWidth: BUTTON_TABLE_MIN_WIDTH }}>
        <Section label="Variants — size md · radius default">
          <StateHeader />
          {Object.keys(buttonVariantTokens).map((variant) => (
            <Row
              key={variant}
              label={variant}
              variant={variant as keyof typeof buttonVariantTokens}
              size="md"
              radius="default"
              backgroundColor={variant === 'outline-white' ? '#000' : undefined}
            />
          ))}
        </Section>

        <Section label="Sizes — variant default · radius default">
          <StateHeader />
          {Object.keys(buttonSizeTokens).map((size) => (
            <Row
              key={size}
              label={size}
              variant="default"
              size={size as keyof typeof buttonSizeTokens}
              radius="default"
            />
          ))}
        </Section>

        <Section label="Radius — variant shadow · size md">
          <StateHeader />
          {Object.keys(buttonRadiusTokens).map((radius) => (
            <Row
              key={radius}
              label={radius}
              variant="shadow"
              size="md"
              radius={radius as keyof typeof buttonRadiusTokens}
            />
          ))}
        </Section>
      </div>
    </div>
  ),
};

// ─── Auxiliary ───────────────────────────────────────────────────────────────

export const Auxiliary: Story = {
  parameters: { controls: { disable: true } },
  render: () => (
    <div style={{ padding: '40px 48px', maxWidth: 700 }}>
      <Section label="Dropdown">
        <DropdownButton {...baseArgs}>Dropdown action</DropdownButton>
      </Section>
      <Section label="Popover">
        <PopoverButton {...baseArgs}>Popover action</PopoverButton>
      </Section>
      <Section label="Plain — asChild with anchor">
        <PlainButton {...baseArgs}>
          <a href="#" onClick={(e) => e.preventDefault()}>
            Plain action
          </a>
        </PlainButton>
      </Section>
    </div>
  ),
};
