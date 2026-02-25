import { isNil } from 'lodash-es';
import React, { ReactElement, type ReactNode } from 'react';

import { useBoundState, usePersistentCallback } from '@/packages/utils';

import * as TabsPrimitives from './primitives';

export type TabProps = {
  value: string;
  title: ReactNode;
  icon?: ReactNode;
  children?: ReactNode;
};

export const Tab = (_props: TabProps) => null;

export type TabsProps = Pick<
  TabsPrimitives.RootProps,
  'defaultValue' | 'value' | 'onValueChange'
> & {
  children?: ReactElement<TabProps>[];
  variant?: 'default' | 'button' | 'line';
};

export const Tabs = ({
  children,
  defaultValue,
  value,
  onValueChange,
  variant = 'default',
  ...props
}: TabsProps) => {
  const tabs = React.Children.toArray(children).filter((child) => {
    return React.isValidElement<TabProps>(child) && child.type === Tab;
  }) as ReactElement<TabProps>[];

  const defaultTabValue = tabs[0]?.props.value;
  const resolvedDefaultValue = defaultValue ?? defaultTabValue;
  const [activeTab, setActiveTab] = useBoundState(value ?? (resolvedDefaultValue || ''));

  const isControlled = !isNil(value);
  const handleValueChange = usePersistentCallback((nextValue: string) => {
    if (!isControlled) {
      setActiveTab(nextValue);
    }
    onValueChange?.(nextValue);
  });

  return (
    <TabsPrimitives.Root
      defaultValue={resolvedDefaultValue}
      value={isControlled ? value : undefined}
      onValueChange={handleValueChange}
      {...props}
    >
      <TabsPrimitives.List variant={variant}>
        {tabs.map((tab) => {
          return (
            <TabsPrimitives.Trigger
              key={tab.props.value}
              value={tab.props.value}
              variant={variant}
              icon={tab.props.icon}
              isActive={activeTab === tab.props.value}
            >
              {tab.props.title}
            </TabsPrimitives.Trigger>
          );
        })}
      </TabsPrimitives.List>

      {tabs.map((tab) => {
        if (isNil(tab.props.children)) return null;
        return (
          <TabsPrimitives.Content key={tab.props.value} value={tab.props.value}>
            {tab.props.children}
          </TabsPrimitives.Content>
        );
      })}
    </TabsPrimitives.Root>
  );
};
