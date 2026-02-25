'use client';

import { Slot } from '@radix-ui/react-slot';
import * as TabsPrimitive from '@radix-ui/react-tabs';
import { type ComponentPropsWithoutRef, forwardRef, ReactNode } from 'react';
import React from 'react';

import { classNames } from '@/packages/styles/classNames';

import { Button } from '../Button';
import * as styles from './Tabs.css';

export type RootProps = ComponentPropsWithoutRef<typeof TabsPrimitive.Root>;
export const Root = forwardRef<HTMLDivElement, RootProps>(({ className, ...props }, ref) => {
  return <TabsPrimitive.Root ref={ref} {...props} className={classNames(styles.root, className)} />;
});
Root.displayName = 'Root';

export type ListProps = ComponentPropsWithoutRef<typeof TabsPrimitive.List> & {
  variant: 'default' | 'button' | 'line';
};
export const List = forwardRef<HTMLDivElement, ListProps>(
  ({ variant, className, ...props }, ref) => {
    return (
      <TabsPrimitive.List
        {...props}
        ref={ref}
        className={classNames(
          styles.list,
          variant === 'default' ? styles.defaultList : '',
          className,
        )}
      />
    );
  },
);
List.displayName = 'List';

export type TriggerProps = ComponentPropsWithoutRef<typeof TabsPrimitive.Trigger> & {
  variant: 'default' | 'button' | 'line';
  icon?: ReactNode;
  isActive?: boolean;
};
export const Trigger = forwardRef<HTMLButtonElement, TriggerProps>(
  ({ variant, value, children, icon, isActive, ...props }, ref) => {
    return (
      <Button
        asChild
        size="xs"
        variant={isActive ? 'shadow' : 'ghost'}
        isPlain={variant === 'line'}
        className={classNames(variant === 'line' ? styles.lineTrigger : '')}
        {...props}
      >
        <TabsPrimitive.Trigger value={value} ref={ref}>
          {icon && <Slot data-slot="icon">{icon}</Slot>}
          {children}
        </TabsPrimitive.Trigger>
      </Button>
    );
  },
);
Trigger.displayName = 'Trigger';

export type ContentProps = ComponentPropsWithoutRef<typeof TabsPrimitive.Content>;
export const Content = forwardRef<HTMLDivElement, ContentProps>(({ className, ...props }, ref) => {
  return (
    <TabsPrimitive.Content ref={ref} {...props} className={classNames(styles.content, className)} />
  );
});
Content.displayName = 'Content';
