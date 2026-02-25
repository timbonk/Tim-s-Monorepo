import type { Meta, StoryObj } from '@storybook/react-vite';
import React from 'react';

import { Checkbox } from './Checkbox';

const meta = {
  title: 'UI/Checkbox',
  component: Checkbox,
  tags: ['autodocs'],
} satisfies Meta<typeof Checkbox>;

export default meta;

type Story = StoryObj;

export const Default: Story = {
  render: () => <Checkbox />,
};

export const Indeterminate: Story = {
  render: () => <Checkbox checked="indeterminate" />,
};

export const Disabled: Story = {
  render: () => <Checkbox disabled />,
};

export const CheckedAndDisabled: Story = {
  render: () => <Checkbox checked disabled />,
};
