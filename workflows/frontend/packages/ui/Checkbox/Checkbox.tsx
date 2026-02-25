'use client';

import * as CheckboxPrimitive from '@radix-ui/react-checkbox';
import React, { forwardRef } from 'react';

import { classNames } from '@/packages/styles/classNames';

import { IconCheckOutline12, IconMinusOutline12 } from '../Icons';
import * as styles from './Checkbox.css';

export type CheckboxProps = React.ComponentPropsWithoutRef<typeof CheckboxPrimitive.Root>;

const Checkbox = forwardRef<React.ElementRef<typeof CheckboxPrimitive.Root>, CheckboxProps>(
  ({ className, ...props }, ref) => (
    <CheckboxPrimitive.Root ref={ref} className={classNames(styles.root, className)} {...props}>
      <CheckboxPrimitive.Indicator className={styles.indicator}>
        <IconCheckOutline12
          data-slot="icon"
          className={classNames(styles.icon, styles.checkIcon)}
        />
        <IconMinusOutline12
          data-slot="icon"
          className={classNames(styles.icon, styles.indeterminateMark)}
        />
      </CheckboxPrimitive.Indicator>
    </CheckboxPrimitive.Root>
  ),
);

Checkbox.displayName = CheckboxPrimitive.Root.displayName;

export { Checkbox };
