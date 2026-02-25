import type { Meta, StoryObj } from '@storybook/react-vite';
import React from 'react';

import { Button } from '../Button';
import { Tooltip } from './Tooltip';

const meta = {
  title: 'UI/Tooltip',
  component: Tooltip,
  tags: ['autodocs'],
  parameters: {
    controls: {
      include: ['tooltip', 'portalled', 'variant'],
    },
  },
  args: {
    children: <Button>Hover me</Button>,
    tooltip: 'Tooltip content',
    portalled: true,
  },
  argTypes: {
    tooltip: {
      control: 'text',
      table: {
        type: { summary: 'string' },
      },
    },
    portalled: {
      control: 'boolean',
    },
    children: {
      table: { disable: true },
      control: false,
    },
    variant: {
      control: 'select',
      options: ['default', 'small'],
    },
  },
} satisfies Meta<typeof Tooltip>;

export default meta;
type Story = StoryObj<typeof meta>;

export const Playground: Story = {};
