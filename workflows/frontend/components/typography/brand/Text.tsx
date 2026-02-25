// Typography/Text.tsx - Base text component

import React from 'react';
import { twMerge } from 'tailwind-merge';
import { TYPOGRAPHY, TypographyVariant, TypographyAlignment } from './Tokens';

// Base Text component props
export interface TextProps {
  children: React.ReactNode;
  variant: TypographyVariant;
  align?: TypographyAlignment;
  justify?: 'start' | 'end' | 'center' | 'between' | 'around' | 'evenly';
  className?: string;
  testId?: string;
  id?: string;
  removeMargin?: boolean; // Only way to remove default margins
  isBorder?: boolean;
  isSecondary?: boolean; // Prop to apply secondary text color
  isTertiary?: boolean; // Prop to apply tertiary text color
}

// The primary Text component - Engineers must use a predefined variant
export const Text: React.FC<TextProps> = ({
  children,
  variant,
  align = 'left',
  justify = 'start',
  className = '',
  testId,
  id,
  removeMargin = false,
  isBorder = false,
  isSecondary = false, // Default to false
  isTertiary = false,
}) => {
  const variantConfig = TYPOGRAPHY.variants[variant];
  const ElementType = variantConfig.element as React.ElementType;

  // Combine variant classes with alignment and custom classes
  const classes = twMerge(
    variantConfig.classes,
    TYPOGRAPHY.alignments[align],
    TYPOGRAPHY.justifications[justify],
    removeMargin ? '' : variantConfig.marginBottom,
    isBorder ? TYPOGRAPHY.border.bottom : '',
    isSecondary ? 'text-secondary' : '',
    isTertiary ? 'text-slate-300' : '',
    className,
  );

  return (
    <ElementType className={classes} data-testid={testId} id={id}>
      {children}
    </ElementType>
  );
};
