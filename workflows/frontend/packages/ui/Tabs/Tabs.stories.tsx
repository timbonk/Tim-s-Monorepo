import type { Meta, StoryObj } from '@storybook/react-vite';
import React from 'react';

import { Tab, Tabs } from './Tabs';

const meta = {
  title: 'UI/Tabs',
  component: Tabs,
} satisfies Meta<typeof Tabs>;

export default meta;
type Story = StoryObj<typeof meta>;

const Section = ({ label, children }: { label: string; children: React.ReactNode }) => (
  <div style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
    <div
      style={{
        fontSize: 11,
        fontFamily: 'monospace',
        letterSpacing: '0.08em',
        textTransform: 'uppercase',
        color: '#888',
      }}
    >
      {label}
    </div>
    {children}
  </div>
);

export const Variants: Story = {
  render: () => (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 32, maxWidth: 720 }}>
      <Section label="Default">
        <Tabs variant="default">
          <Tab value="details" title="Details" />
          <Tab value="settings" title="Settings" />
          <Tab value="activity" title="Activity" />
        </Tabs>
      </Section>

      <Section label="Button">
        <Tabs variant="button">
          <Tab value="details" title="Details" />
          <Tab value="settings" title="Settings" />
          <Tab value="activity" title="Activity" />
        </Tabs>
      </Section>

      <Section label="Line">
        <Tabs variant="line">
          <Tab value="details" title="Details" />
          <Tab value="settings" title="Settings" />
          <Tab value="activity" title="Activity" />
        </Tabs>
      </Section>

      <Section label="Default with scrollable content">
        <Tabs variant="default">
          <Tab value="first" title="First">
            <div style={{ maxHeight: 120, overflowY: 'auto' }}>
              <div style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
                {Array.from({ length: 8 }).map((_, index) => (
                  <div key={index}>First tab row {index + 1}</div>
                ))}
              </div>
            </div>
          </Tab>
          <Tab value="second" title="Second">
            <div style={{ maxHeight: 120, overflowY: 'auto' }}>
              <div style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
                {Array.from({ length: 6 }).map((_, index) => (
                  <div key={index}>Second tab item {index + 1}</div>
                ))}
                <div>Second tab summary block</div>
              </div>
            </div>
          </Tab>
          <Tab value="third" title="Third">
            <div style={{ maxHeight: 120, overflowY: 'auto' }}>
              <div style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
                <div>Third tab introduction</div>
                {Array.from({ length: 7 }).map((_, index) => (
                  <div key={index}>Third tab event {index + 1}</div>
                ))}
              </div>
            </div>
          </Tab>
        </Tabs>
      </Section>
    </div>
  ),
};
