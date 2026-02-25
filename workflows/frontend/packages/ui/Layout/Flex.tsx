import React, { forwardRef } from 'react';

import { classNames } from '@/packages/styles/classNames';

import { Box, BoxProps } from './Box';

const JUSTIFY_CONTENT_MAP = {
  start: 'flex-start',
  end: 'flex-end',
  center: 'center',
  between: 'space-between',
  around: 'space-around',
  evenly: 'space-evenly',
} as const;

const ALIGN_MAP = {
  start: 'flex-start',
  end: 'flex-end',
  center: 'center',
  baseline: 'baseline',
  stretch: 'stretch',
} as const;

export type FlexProps = Omit<BoxProps, 'direction' | 'align' | 'alignY' | 'wrap'> & {
  vertical?: boolean;
  align?: keyof typeof JUSTIFY_CONTENT_MAP;
  alignY?: keyof typeof ALIGN_MAP;
  wrap?: 'nowrap' | 'wrap' | 'wrap-reverse';
};

export const Flex = forwardRef<HTMLDivElement, Omit<FlexProps, 'ref'>>(
  ({ children, className, style, vertical, align, alignY, wrap, ...props }, ref) => {
    return (
      <Box
        {...props}
        ref={ref}
        className={classNames('flex', className)}
        style={{
          ...style,
          flexDirection: vertical ? 'column' : 'row',
          alignItems: alignY ? ALIGN_MAP[alignY] : undefined,
          justifyContent: align ? JUSTIFY_CONTENT_MAP[align] : undefined,
          flexWrap: wrap,
        }}
      >
        {children}
      </Box>
    );
  },
);

Flex.displayName = 'Flex';

export type FlexItemProps = Omit<BoxProps, 'align' | 'grow' | 'shrink' | 'basis'> & {
  grow?: number;
  shrink?: number;
  basis?: string;
  align?: keyof typeof ALIGN_MAP;
};

export const FlexItem = forwardRef<HTMLDivElement, Omit<FlexItemProps, 'ref'>>(
  ({ children, style, grow = 0, shrink = 0, basis = 'auto', align, ...props }, ref) => {
    return (
      <Box
        {...props}
        ref={ref}
        style={{
          ...style,
          flexGrow: grow,
          flexShrink: shrink,
          flexBasis: basis,
          alignSelf: align ? ALIGN_MAP[align] : undefined,
        }}
      >
        {children}
      </Box>
    );
  },
);

FlexItem.displayName = 'FlexItem';

export const ScrollableFlexItem = forwardRef<HTMLDivElement, Omit<BoxProps, 'ref'>>(
  ({ className, ...props }, ref) => {
    return (
      <FlexItem grow={1} style={{ position: 'relative', overflow: 'hidden' }} className={className}>
        <Box
          {...props}
          style={{ position: 'absolute', inset: 0, overflow: 'auto' }}
          data-slot="scroll-container"
          ref={ref}
        />
      </FlexItem>
    );
  },
);

ScrollableFlexItem.displayName = 'ScrollableFlexItem';
