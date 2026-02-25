import * as TooltipPrimitive from '@radix-ui/react-tooltip';
import { assignInlineVars } from '@vanilla-extract/dynamic';
import React, { Fragment, ReactNode } from 'react';

import { classNames } from '@/packages/styles/classNames';

import * as styles from './Tooltip.css';
import { tooltipTokens } from './Tooltip.tokens';

export type TooltipProps = {
  children: ReactNode;
  tooltip: ReactNode;
  portalled?: boolean;
  className?: string;
  variant?: 'default' | 'small';
  sideOffset?: number;
  alignOffset?: number;
};

export const Tooltip = ({
  children,
  tooltip,
  portalled = true,
  className,
  variant = 'default',
  sideOffset = 10,
  alignOffset = 0,
}: TooltipProps) => {
  const Portal = portalled ? TooltipPrimitive.Portal : Fragment;

  const variables = assignInlineVars({
    ...tooltipTokens[variant],
  });

  return (
    <TooltipPrimitive.Root>
      <TooltipPrimitive.Trigger asChild>{children}</TooltipPrimitive.Trigger>
      <Portal>
        <TooltipPrimitive.Content
          data-slot="tooltip-content"
          className={classNames(styles.tooltipContent, className)}
          sideOffset={sideOffset}
          alignOffset={alignOffset}
          style={variables}
        >
          {tooltip}
        </TooltipPrimitive.Content>
      </Portal>
    </TooltipPrimitive.Root>
  );
};
