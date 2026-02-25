// TextContainer.tsx - Text container design tokens and components

import React from 'react';
import { twMerge } from 'tailwind-merge';
import { Text, TextProps } from '@/components/typography/brand/Text';
import { TypographyVariant } from '@/components/typography/brand/Tokens';

// Define the container design tokens
export const TEXT_CONTAINER = {
  // Container styles for different typography variants
  containers: {
    // Heading variants
    // INACTIVE - REMOVE COMMENT AFTER FIRST USE
    'heading-1': {
      padding: 'py-4 px-0',
      margin: '',
      border: 'border-t border-t-border pt-4 mt-2',
      display: 'flex flex-col gap-2',
    },
    // INACTIVE - REMOVE COMMENT AFTER FIRST USE
    'heading-2': {
      padding: 'py-3 px-0',
      margin: '',
      border: 'border-t border-t-border pt-4 mt-2',
      display: 'flex flex-col gap-2',
    },
    // INACTIVE - REMOVE COMMENT AFTER FIRST USE
    'heading-3': {
      padding: 'py-2 px-0',
      margin: '',
      border: 'border-t border-t-border pt-4 mt-2',
      display: 'flex flex-col gap-2',
    },
    // INACTIVE - REMOVE COMMENT AFTER FIRST USE
    'heading-4': {
      padding: 'py-2 px-0',
      margin: '',
      border: 'border-t border-t-border pt-4 mt-2',
      display: 'flex flex-col gap-2',
    },
    // ACTIVE
    'heading-5': {
      padding: 'py-1 px-0',
      margin: '',
      border: 'border-t border-t-border pt-4 mt-4',
      display: 'flex flex-col gap-2',
    },
    // ACTIVE
    'heading-6': {
      padding: 'py-1 px-0',
      margin: '',
      border: 'border-t border-t-border pt-4 mt-4',
      display: 'flex flex-col gap-2',
    },
    // Body variants
    // INACTIVE - REMOVE COMMENT AFTER FIRST USE
    'body-lg': {
      padding: 'py-2 px-0',
      margin: 'gap-2',
      border: '',
      display: 'flex flex-col',
    },
    // ACTIVE
    body: {
      padding: 'py-1 px-0',
      margin: 'gap-1',
      border: '',
      display: 'flex flex-col',
    },
    // ACTIVE
    'body-sm': {
      padding: 'py-0.5 px-0',
      margin: 'gap-0.5',
      border: '',
      display: 'flex flex-col',
    },
    // INACTIVE - REMOVE COMMENT AFTER FIRST USE
    'body-xs': {
      padding: 'py-0 px-0',
      margin: 'gap-1',
      border: '',
      display: 'flex flex-col',
    },
    // Special sections
    // INACTIVE - REMOVE COMMENT AFTER FIRST USE
    section: {
      padding: 'py-3 px-0',
      margin: '',
      border: 'border-t border-t-border pt-2',
      display: '',
    },
    // INACTIVE - REMOVE COMMENT AFTER FIRST USE
    subsection: {
      padding: 'py-2 px-0',
      margin: '',
      border: '',
      display: '',
    },
  },
} as const;

// Type definitions
export type TextContainerType = keyof typeof TEXT_CONTAINER.containers;

// HeadingContainer component props (keeping the name for backward compatibility)
export interface HeadingContainerProps {
  children: React.ReactNode;
  className?: string;
  variant: TypographyVariant | 'section' | 'subsection';
  isBorder?: boolean;
  isGap?: boolean;
  id?: string;
  textProps?: Omit<TextProps, 'variant'>;
  justify?: 'start' | 'end' | 'center' | 'between' | 'around' | 'evenly';
  direction?: 'row' | 'column';
  gap?: 'none' | 'xs' | 'sm' | 'md' | 'lg';
}

// TextContainer component props
export interface TextContainerProps {
  children: React.ReactNode;
  className?: string;
  variant: TypographyVariant | 'section' | 'subsection';
  isBorder?: boolean;
  isForm?: boolean;
  id?: string;
  textProps?: Omit<TextProps, 'variant'>;
  direction?: 'row' | 'column';
  gap?: 'none' | 'xs' | 'sm' | 'md' | 'lg';
  justify?: 'start' | 'end' | 'center' | 'between' | 'around' | 'evenly';
}

// Gap mapping
const gapSizes = {
  none: '',
  xs: 'gap-0',
  sm: 'gap-0.5',
  md: 'gap-3',
  lg: 'gap-4',
};

// Add justification mapping
const justifyOptions = {
  start: 'justify-start',
  end: 'justify-end',
  center: 'justify-center',
  between: 'justify-between',
  around: 'justify-around',
  evenly: 'justify-evenly',
};

/**
 * TextContainer - A consistent container for text elements
 *
 * Combines typography with container styling
 */
export const TextContainer: React.FC<TextContainerProps> = ({
  children,
  className = '',
  variant,
  isBorder = false,
  isForm = false,
  id,
  textProps = {},
  direction = 'column',
  gap,
  justify,
}) => {
  // Get container config based on variant
  const containerConfig =
    TEXT_CONTAINER.containers[variant as TextContainerType] || TEXT_CONTAINER.containers['body-sm'];

  // For row direction with justify, always use flex with items-center
  const displayClass =
    direction === 'row' || justify
      ? `flex ${direction === 'row' ? 'flex-row' : 'flex-col'} items-center`
      : containerConfig.display;

  const gapClass = gap ? gapSizes[gap] : containerConfig.margin;
  const justifyClass = justify ? justifyOptions[justify] : '';

  // Combine all styles
  const containerStyles = twMerge(
    'w-full',
    containerConfig.padding,
    displayClass,
    gapClass,
    justifyClass,
    isBorder ? containerConfig.border : '',
    isForm ? 'gap-y-6' : '',
    className,
  );

  return (
    <div className={containerStyles} id={id}>
      {typeof children === 'string' ? (
        <Text variant={variant as TypographyVariant} removeMargin {...textProps}>
          {children}
        </Text>
      ) : (
        children
      )}
    </div>
  );
};
